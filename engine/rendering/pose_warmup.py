"""Bounded, synchronous speculative geometry prewarm.

Visible requests always render exactly and are never deferred. Only optional
work is budgeted; an individual Python pose is non-preemptible.
"""
from collections import OrderedDict
from time import perf_counter

class PoseWarmup:
    def __init__(self,budget_ms=3.,max_jobs=1,max_pending=64):
        self.budget_ms=budget_ms;self.max_jobs=max_jobs;self.max_pending=max_pending
        self.pending=OrderedDict();self.completed=0;self.failed=0;self.last_ms=0.
        self.estimate_ms=0.5
    def begin(self):
        self.pending.clear();self.last_ms=0.
    def offer(self,scene,pose):
        key=scene.pose_key(*pose)
        if (key in scene.cache or len(scene.cache)>=scene.MAX_POSES or scene.bytes>=scene.MAX_BYTES*.8
                or len(self.pending)>=self.max_pending):return
        self.pending.setdefault((id(scene),key),(scene,pose))
    def run(self,available_ms=None):
        budget=self.budget_ms if available_ms is None else max(0.,min(self.budget_ms,available_ms))
        start=perf_counter();jobs=0
        while self.pending and jobs<self.max_jobs:
            remaining=budget-(perf_counter()-start)*1000
            if remaining<self.estimate_ms:break
            _,(scene,pose)=self.pending.popitem(last=False)
            if scene.pose_key(*pose) in scene.cache:continue
            t=perf_counter()
            try:
                scene.pose(*pose);self.completed+=1
            except ValueError:self.failed+=1
            self.estimate_ms=max(.1,.75*self.estimate_ms+.25*(perf_counter()-t)*1000)
            jobs+=1
        self.last_ms=(perf_counter()-start)*1000
        self.pending.clear()
        return jobs
