"""Frame-local exact voxel scheduling; workers never touch SDL or world state."""
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
import os
import sys
from threading import get_ident

from engine.rendering.native_ordered import backend,render_jobs

# Global reusable worker pool; no per-battle threads or queued work across frames.
_POOLS={}
def _pool(workers):
    if workers not in _POOLS:
        _POOLS[workers]=ThreadPoolExecutor(max_workers=workers,thread_name_prefix='ordered-voxel')
    return _POOLS[workers]

class VoxelBatch:
    MAX_JOBS=1024
    MAX_PIXELS=48*1024*1024
    MAX_NATIVE_BYTES=96*1024*1024
    MIN_JOBS=128
    MIN_PARALLEL=320

    def __init__(self,workers=None):
        if workers is None:
            try:workers=int(os.environ.get('OPENCRS_VOXEL_WORKERS','4'))
            except ValueError:workers=4
        self.workers=max(0,min(8,workers,os.cpu_count() or 1))
        self.owner=get_ident()
        self.stats={}

    def prepare(self,units,surface,map_system):
        """Return only eligible units; missing entries use existing serial draw.

        Request gathering and SDL operations run on the owning thread. Each
        sprite's projection/part/index caches have exactly one writer (main).
        Workers only process immutable inputs and disjoint output buffers. All
        work is joined before painter order or warmup resumes.
        """
        if get_ident()!=self.owner:raise RuntimeError('VoxelBatch must run on its owner thread')
        self.stats=dict(visible=0,culled=0,hits=0,unique_misses=0,reused=0,workers=0,deferred=0)
        native=backend()
        if self.workers==0 or native is None or sys.byteorder!='little':return {}
        ready={};pending={};groups=OrderedDict();refs={};bytes_pending=0
        view=surface.get_rect()
        for unit in units:
            prepare=getattr(unit,'prepare_voxel_draw',None)
            request=prepare(view,map_system) if prepare else None
            if request is False:
                ready[id(unit)]=False;self.stats['culled']+=1;continue
            if request is None:continue
            self.stats['visible']+=1
            sprite=unit.shp
            spec=sprite.image_spec(*request[2],**request[3])
            key=spec[0]
            if key[7]!='ordered':continue
            image=sprite.cached_image(key)
            if image is not None:
                ready[id(unit)]=(*request,image);self.stats['hits']+=1;continue
            job=(sprite,key)
            if job in pending:
                refs[id(unit)]=(request,job);self.stats['reused']+=1;continue
            size=4*sprite.canvas_size[0]*sprite.canvas_size[1]
            if len(pending)>=self.MAX_JOBS or bytes_pending+size>self.MAX_PIXELS:
                self.stats['deferred']+=1;continue
            bytes_pending+=size
            pending[job]=spec;refs[id(unit)]=(request,job)
            groups.setdefault(sprite,[]).append(spec)
        self.stats['unique_misses']=len(pending)
        if not groups:return ready
        # Small queues use the ordinary immediate image path; avoids native
        # descriptor setup and thread overhead where it does not pay off.
        if len(pending)<self.MIN_PARALLEL or self.workers==1:
            self.stats['workers']=1
            images={}
            for sprite,specs in groups.items():
                for spec in specs:
                    key,args=spec
                    images[sprite,key]=sprite.image(*args,factors=key[5],shadow_enabled=key[6],
                                                    raster=key[7],gradient=key[8],light_profile=key[9])
            for unit_id,(request,job) in refs.items():ready[unit_id]=(*request,images[job])
            return ready
        # Prepare cache state and foreign descriptors serially; native threads
        # never enter Python scene caches. Chunk contiguous descriptors rather
        # than dispatching one tiny C call per unit.
        jobs=[];identities=[];native_bytes=0
        for sprite,specs in groups.items():
            for spec in specs:
                if native_bytes>=self.MAX_NATIVE_BYTES:
                    self.stats['deferred']+=1;continue
                try:pose_key,job=sprite.plan_ordered_pixels(spec,native)
                except ValueError:continue
                native_bytes+=len(job.body)
                if native_bytes>self.MAX_NATIVE_BYTES:
                    self.stats['deferred']+=1;continue
                jobs.append(job);identities.append((sprite,spec,pose_key))
        if not jobs:return ready
        use_threads=self.workers>1 and len(jobs)>=self.MIN_JOBS
        workers=min(self.workers,(len(jobs)+self.MIN_JOBS-1)//self.MIN_JOBS) if use_threads else 1
        self.stats['workers']=workers
        if workers>1:
            # Striped jobs balance large sprites and cached lightweight poses.
            slices=[jobs[i::workers] for i in range(workers)]
            futures=[_pool(workers).submit(render_jobs,native,chunk) for chunk in slices]
            from concurrent.futures import wait
            wait(futures)
            results=[f.result() for f in futures]
            codes=[results[i%workers][i//workers] for i in range(len(jobs))]
        else:codes=render_jobs(native,jobs)
        images={}
        for (sprite,spec,pose_key),job,code in zip(identities,jobs,codes):
            try:pose,pixels=job.finish(code)
            except ValueError:continue  # original per-unit fallback
            sprite.ordered_scene.remember_pose(pose_key,pose)
            images[sprite,spec[0]]=sprite.finish_pixels(spec,pixels)
        for unit_id,(request,job) in refs.items():
            image=images.get(job)
            if image is not None:ready[unit_id]=(*request,image)
        return ready
