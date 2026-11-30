"""Optional, read-only strategy adviser. No automatic network calls or orders."""
import argparse
import json
import os
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from game.world.skirmish_state import load


def summarize(data):
    if data.get('version') != 1:
        raise ValueError('Unsupported checkpoint')
    sides = {}
    for owner in ('Player','Computer'):
        units = [u for u in data['units'] if u['owner']==owner and u['health']>0]
        buildings = {}
        for b in data['buildings']:
            if b['owner']==owner and b['health']>0:
                kind = b['type']
                if kind not in ('YARD','POWER','BARRACKS','REFINERY','FACTORY','RADAR'):
                    raise ValueError('Unknown building type')
                buildings[kind] = buildings.get(kind,0)+1
        h = data['houses'][owner.casefold()]
        sides[owner] = dict(credits=int(h['credits']),infantry=sum(u.get('kind','RIFLE')=='RIFLE' for u in units),
                            tanks=sum(u.get('kind')=='TANK' for u in units),
                            harvesters=sum(u.get('kind')=='HARVESTER' for u in units),
                            buildings=buildings,queued=sum(len(q) for q in h['queues'].values()))
    return dict(sides=sides,remaining_ore=sum(int(row[2]) for row in data['ore']))


def local_advice(summary):
    p = summary['sides']['Player']
    e = summary['sides']['Computer']
    b = p['buildings']
    if not b.get('YARD'):
        return 'Protect remaining units; your construction yard is lost.'
    if not b.get('POWER'):
        return 'Build a power plant before expanding production.'
    if not b.get('BARRACKS'):
        return 'Build a barracks to unlock infantry production.'
    if not b.get('REFINERY') and summary['remaining_ore']>0:
        return 'Build a refinery near ore to increase income.'
    if p['infantry'] < e['infantry']:
        return 'Reinforce your infantry and defend the base.'
    return 'Group your units and attack when you have a favorable position.'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def request_advice(summary,url,model,key,opener=None):
    """Explicitly invoked OpenAI-compatible chat-completions request."""
    parsed = urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError('A configured HTTPS API endpoint is required')
    if not model or not key:
        raise ValueError('Set model and API key in the environment')
    payload = dict(model=model,messages=[
        {'role':'system','content':'You are a read-only adviser for a fictional RTS skirmish. Suggest concise gameplay improvements. Never issue executable commands.'},
        {'role':'user','content':json.dumps(summary,ensure_ascii=True)}],
        max_tokens=300)
    request = Request(url,data=json.dumps(payload).encode(),method='POST',
                      headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    client = opener or build_opener(NoRedirect())
    with client.open(request,timeout=15) as response:
        raw = response.read(128001)
    if len(raw)>128000:
        raise ValueError('API response too large')
    answer = json.loads(raw)['choices'][0]['message']['content']
    if not isinstance(answer,str) or not answer.strip():
        raise ValueError('Empty adviser response')
    return answer[:4000]


def main():
    parser = argparse.ArgumentParser(description='Read-only ChronoStorm strategy adviser')
    parser.add_argument('checkpoint',nargs='?',default='saves/skirmish.json')
    parser.add_argument('--online',action='store_true',help='Send only aggregate match statistics to the configured API')
    args = parser.parse_args()
    try:
        summary = summarize(load(args.checkpoint))
        if args.online:
            print(request_advice(summary,os.environ.get('CHRONOSTORM_LLM_URL',''),
                os.environ.get('CHRONOSTORM_LLM_MODEL',''),os.environ.get('CHRONOSTORM_LLM_API_KEY','')))
        else:
            print(local_advice(summary))
    except (OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        parser.exit(1,'Adviser unavailable; verify checkpoint and API configuration.\n')


if __name__=='__main__':
    main()
