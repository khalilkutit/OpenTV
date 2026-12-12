import json, re, urllib.request, urllib.parse
from pathlib import Path
BASE = 'https://aloula.faulio.com/api'
P = Path(__file__).with_name('DK_Arabic_Free_TV_Pilot.m3u')
def get(url):
    with urllib.request.urlopen(url, timeout=15) as r:
        return r.read().decode('utf-8-sig')
def api(path): return json.loads(get(BASE + path))
def variants(url):
    lines = get(url).splitlines()
    if not lines or lines[0].strip() != '#EXTM3U': raise ValueError('Not HLS')
    if any('#EXT-X-KEY:' in x and 'METHOD=NONE' not in x for x in lines): raise ValueError('Protected/encrypted stream; skipped')
    out=[]
    for i,line in enumerate(lines[:-1]):
        if line.startswith('#EXT-X-STREAM-INF:'):
            res=re.search(r'RESOLUTION=(\d+)x(\d+)',line)
            if res:
                bw=re.search(r'(?:^|,)BANDWIDTH=(\d+)',line.split(':',1)[1])
                out.append((int(res[2]),int(bw[1]) if bw else 0,urllib.parse.urljoin(url,lines[i+1].strip()),line))
    if not out: raise ValueError('No advertised resolution')
    h,_,best,attrs=max(out)
    if h<720: raise ValueError(f'Only {h}p available')
    media=get(best)
    if not media.startswith('#EXTM3U') or any('#EXT-X-KEY:' in x and 'METHOD=NONE' not in x for x in media.splitlines()): raise ValueError('Unavailable or encrypted variant')
    # Keep master when external audio is used, otherwise audio may disappear.
    return h, url if 'AUDIO=' in attrs else best

def clean(x): return str(x).replace('"','').replace('\n',' ').replace('\r',' ')
def classify(slug,title):
    s=(slug+' '+title).lower()
    if any(x in s for x in ('radio','إذاعة','اذاعة')): return None,None
    if 'quran' in s or 'القرآن' in s: return '02 - قنوات إسلامية','AlQuranAlKareemTV.sa'
    if 'sunn' in s or 'السنة' in s: return '02 - قنوات إسلامية','AlSunnahAlNabawiyahTV.sa'
    if slug in ('saudia','saudiatv') or title.strip() in ('السعودية','قناة السعودية'): return '03 - برامج ومسلسلات','AlSaudiya.sa'
    if any(x in s for x in ('news','ekhbar','ikhbar','الإخبارية','الآن','alaan')): return '01 - قنوات الأخبار',f'Aloula.{slug}'
    if 'sport' in s or 'رياض' in s: return '06 - قنوات رياضية',f'Aloula.{slug}'
    return '03 - برامج ومسلسلات',f'Aloula.{slug}'

def main():
    raw=P.read_text(encoding='utf-8-sig').splitlines()
    entries={}
    for i,l in enumerate(raw[:-1]):
        if l.startswith('#EXTINF:'):
            m=re.search(r'tvg-id="([^"]+)"',l)
            if m: entries[m[1]]=(l,raw[i+1])
    channels=api('/v1/channels')
    if not isinstance(channels,list): raise ValueError('Unexpected API response')
    changed=0
    for c in channels:
        if not c.get('has_live'): continue
        slug=str(c['url']); title=clean(c['title']); group,key=classify(slug,title)
        if not key: continue
        try:
            url=api(f'/v1.1/channels/{int(c["id"])}/player')['streams']['hls']
            h,best=variants(url)
            old=entries.get(key,('',''))[0]
            logo=re.search(r'tvg-logo="([^"]+)"',old)
            logo_attr=f' tvg-logo="{logo[1]}"' if logo else ''
            entries[key]=(f'#EXTINF:-1 tvg-id="{clean(key)}"{logo_attr} group-title="{group}",{title} ({h}p max)',best)
            changed+=1; print(f'OK {title}: {h}p')
        except Exception as e: print(f'SKIP {title}: {e}')
    if not changed: print('No HD changes; original retained.'); return
    dest=P.with_name('updated').joinpath(P.name); dest.parent.mkdir(exist_ok=True)
    dest.write_text('#EXTM3U\n'+'\n'.join('\n'.join(x) for x in sorted(entries.values(),key=lambda x: re.search(r'group-title="([^"]+)"',x[0])[1]))+'\n',encoding='utf-8')
    print(f'{changed} HD entries updated: {dest}')
if __name__=='__main__': main()
