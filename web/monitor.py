from pathlib import Path
from datetime import datetime,timedelta
import csv,json,math,collections
R=Path(__file__).parent
D=R/'data'
runs=collections.defaultdict(dict)
for row in csv.DictReader((D/'uniswap_yield_ledger.csv').open(encoding='utf-8-sig')):
    runs[datetime.fromisoformat(row['ts_utc'])][row['key']]=row
end=max(runs); now=runs[end];times=sorted(runs)
cache=json.loads((D/'uniswap_positions_cache.json').read_text(encoding='utf8'))['positions']
assert set(now)<=set(cache) and all(float(x['liquidity'])>0 and abs(float(x['total_usd'])-float(x['p_usd'])-float(x['f_usd']))<.01 for x in now.values())
def btc(rows):return next(float(x['t1_price']) for x in rows.values() if x['token1']=='WBTC')
sig=lambda v:float('%.8g'%float(v))
def status(x):
    t=int(x['tick']);return 'Below' if t<int(x['tick_lower']) else 'Above' if t>=int(x['tick_upper']) else 'In range'
def pair(x,pattern):return [float(x[pattern.format(i)]) for i in range(2)]
def position(k,x):
    w=[runs[t][k] for t in times if k in runs[t]]
    first=next(y for y in w if not y['note']);w=w[w.index(first):]
    # A deposit or withdrawal changes the fee baseline: only compare samples at today's liquidity.
    cur=[y for y in w if y['liquidity']==x['liquidity']]
    changed=len(cur)!=len(w);w=cur;first=w[0]
    start=float(first['total_usd']);v=float(x['total_usd']);claims=float(cache[k]['claimed_fees_usd'])
    opening=pair(first,'f{}_amt');fees=pair(x,'f{}_amt');prices=pair(x,'t{}_price');amounts=pair(x,'t{}_amt')
    assert start>0 and min(prices)>0
    if 'suspicious fee read' not in x['note']: assert abs(sum(p*q for p,q in zip(fees,prices))-float(x['f_usd']))<.001
    drops=[(i,a,b) for i,(a,b) in enumerate(zip(w,w[1:])) if any(j>l for j,l in zip(pair(a,'f{}_amt'),pair(b,'f{}_amt')))]
    # A zero reading that immediately rebounds is not evidence of a payout.
    review=any(i+2<len(w) and float(w[i+2]['f_usd'])>=.8*float(a['f_usd']) for i,a,b in drops) or len(drops)>1 or bool(claims)!=bool(drops)
    if changed and not drops and claims and 'claimed' in w[0]['note'].lower():review=False
    if review:claims=0
    earned=None if review else [max(0,fees[j]-opening[j]+sum(max(0,float(a[f'f{j}_amt'])-float(b[f'f{j}_amt'])) for _,a,b in drops)) for j in range(2)]
    gain=v-start+claims
    return dict(start=start,at=first['ts_utc'],principal=float(x['p_usd']),base=float(first['p_usd']),prior=float(first['f_usd']),gain=gain,pct=100*gain/start,claims=claims,review=review,earned=earned,opening=opening,fees=fees,amounts=amounts,prices=prices,initial=pair(first,'t{}_amt'),hodl=sum(p*q for p,q in zip(prices,pair(x,'init_t{}'))),hold=sum(p*q for p,q in zip(prices,pair(first,'t{}_amt'))),ticks=[int(x[z]) for z in ('tick_lower','tick','tick_upper')],tier=x['fee_tier'],rangePct=100*sum(status(y)=='In range' for y in w)/len(w),samples=len(w))
stats={k:position(k,x) for k,x in now.items()}
names={'ethereum':'Ethereum','optimism':'Optimism','bnb':'BNB Chain','gnosis':'Gnosis','unichain':'Unichain','polygon':'Polygon','monad':'Monad','sonic':'Sonic','xlayer':'X Layer','lens':'Lens','boba':'Boba','filecoin':'Filecoin','zksync':'zkSync','worldchain':'World Chain','hyperevm':'HyperEVM','moonbeam':'Moonbeam','sei':'Sei','soneium':'Soneium','tempo':'Tempo','megaeth':'MegaETH','robinhood':'Robinhood Chain','mantle':'Mantle','arc':'Arc','base':'Base','arbitrum':'Arbitrum','celo':'Celo','avalanche':'Avalanche','ink':'Ink','linea':'Linea','elysium':'Elysium','taiko':'Taiko','scroll':'Scroll','zora':'Zora'}
import re
report=(D/'uniswap_latest_report.md').read_text(encoding='utf8')
assert int(re.search(r'open positions: [*]+(\d+)',report)[1])==len(now)
assert all('`'+x['token_id']+'`' in report for x in now.values())

def window(k,ts):
    w=[runs[t][k] for t in ts if k in runs[t]]
    if not w or k not in runs[ts[0]] or len(w)<.80*len(ts):return None
    if any(x['liquidity']!=now[k]['liquidity'] or 'repaired:' in x['note'] or 'failed' in x['note'] for x in w):return None
    reset=any(float(b[f])<float(a[f]) for a,b in zip(w,w[1:]) for f in ['f0_amt','f1_amt'])
    if reset:
        if end-ts[0]>timedelta(hours=26):return None
        # Zero runs bracketed by nondecreasing balances are ambiguous: estimate from endpoints only.
        good=[x for x in w if float(x['f_usd'])>0]
        if not good or good[0]!=w[0] or good[-1]!=w[-1] or any(float(b[f])<float(a[f]) for a,b in zip(good,good[1:]) for f in ('f0_amt','f1_amt')):return None
    a,b=w[0],w[-1];days=(end-ts[0]).total_seconds()/86400
    if days<=0:return None
    tokens=[y-x for x,y in zip(pair(a,'f{}_amt'),pair(b,'f{}_amt'))];pr=pair(b,'t{}_price');fees=sum(q*p for q,p in zip(tokens,pr));base=float(a['p_usd']);v=float(b['total_usd']);start=float(a['total_usd']);held=sum(q*p for q,p in zip(pair(a,'t{}_amt'),pr))
    old=btc(runs[ts[0]]);gd=100*math.log1p(fees/base)*365/days
    return dict(start=a['ts_utc'],days=days,tokens=tokens,fees=fees,base=base,change=v-start,startValue=start,satChange=1e8*(v/btc(now)-start/old),edge=float(b['p_usd'])+fees-held,apy=100*math.expm1(gd/100) if days>=1 and gd<921 else None,gap=reset or len(w)!=len(ts) or any(j-i>timedelta(hours=3) for i,j in zip(ts,ts[1:])))
# Supplement the long outage from the private 15-minute tracker, matching NFT and liquidity.
phone=collections.defaultdict(dict)
for x in csv.DictReader((D/'phone_history.csv').open(encoding='utf-8-sig')):
    t=datetime.fromisoformat(x['ts_utc']);k=x['key']
    if t<end and k in cache:phone[t][k]=x
for t,y in phone.items():
    if t>=end-timedelta(days=10) and all(abs(t-s)>timedelta(minutes=2) for s in times):runs[t]=y
times=sorted(runs)
recent=[end]
for t in times[-2::-1]:
    if recent[0]-t>timedelta(hours=3) or runs[t].keys()!=now.keys() or end-t>timedelta(hours=24):break
    recent.insert(0,t)
periods={}
for days in [1,7,30,365]:
    target=end-timedelta(days=days);a=max((t for t in times if t<=target),default=None)
    if a and target-a<=timedelta(hours=2):periods[str(days)+'d']=[t for t in times if t>=a]
# ---------- fee-collection (claim) advisor ----------
import urllib.request
GAS_UNITS={'v3':90000,'v4':140000};HOOK_UNITS=170000;GAS_BUFFER=1.5;L2_FEE_USD={'robinhood':0.01,'base':0.05,'arbitrum':0.05,'optimism':0.05,'unichain':0.01,'worldchain':0.01,'soneium':0.01,'ink':0.01,'zora':0.01,'megaeth':0.01,'celo':0.01,'gnosis':0.01,'bnb':0.05,'avalanche':0.05,'linea':0.03,'scroll':0.03,'taiko':0.01,'mantle':0.02}
CLAIM_MARGIN=5.0;CLAIM_CLEAR=1.25
GAS_RPCS={'ethereum':['https://cloudflare-eth.com','https://ethereum-rpc.publicnode.com'],'optimism':['https://mainnet.optimism.io','https://optimism-rpc.publicnode.com'],'bnb':['https://1rpc.io/bnb','https://bsc-dataseed1.bnbchain.org'],'gnosis':['https://gnosis.drpc.org','https://rpc.gnosischain.com'],'unichain':['https://unichain.drpc.org','https://mainnet.unichain.org'],'polygon':['https://polygon.drpc.org','https://rpc-mainnet.matic.quiknode.pro'],'monad':['https://rpc1.monad.xyz','https://rpc.monad.xyz'],'sonic':['https://rpc.soniclabs.com','https://sonic-rpc.publicnode.com'],'xlayer':['https://rpc.xlayer.tech','https://xlayerrpc.okx.com'],'lens':['https://rpc.lens.xyz'],'boba':['https://mainnet.boba.network','https://boba-ethereum.gateway.tenderly.co'],'filecoin':['https://api.node.glif.io/','https://rpc.ankr.com/filecoin'],'zksync':['https://mainnet.era.zksync.io','https://zksync.drpc.org'],'worldchain':['https://worldchain-mainnet.g.alchemy.com/public','https://480.rpc.thirdweb.com'],'hyperevm':['https://rpc.hyperliquid.xyz/evm'],'moonbeam':['https://rpc.api.moonbeam.network','https://moonbeam.api.onfinality.io/public'],'sei':['https://sei.drpc.org','https://evm-rpc.sei-apis.com'],'soneium':['https://rpc.soneium.org'],'tempo':['https://rpc.mainnet.tempo.xyz'],'megaeth':['https://mainnet.megaeth.com/rpc'],'robinhood':['https://rpc.mainnet.chain.robinhood.com','https://robinhood-rpc.publicnode.com'],'mantle':['https://rpc.mantle.xyz','https://mantle-rpc.publicnode.com'],'arc':['https://rpc.mainnet.arc.io','https://rpc.blockdaemon.mainnet.arc.io'],'base':['https://mainnet.base.org/','https://base.gateway.tenderly.co'],'arbitrum':['https://arb1.arbitrum.io/rpc','https://arbitrum-one-rpc.publicnode.com'],'celo':['https://celo.drpc.org','https://forno.celo.org'],'avalanche':['https://api.avax.network/ext/bc/C/rpc','https://avalanche-c-chain-rpc.publicnode.com'],'ink':['https://rpc-gel.inkonchain.com','https://rpc-qnd.inkonchain.com'],'linea':['https://linea.drpc.org','https://rpc.linea.build'],'elysium':['https://rpc.elysium.kinetiq.xyz'],'taiko':['https://rpc.mainnet.taiko.xyz','https://taiko-rpc.publicnode.com'],'scroll':['https://scroll.drpc.org','https://rpc.scroll.io'],'zora':['https://rpc.zora.energy','https://rpc.zora.energy/']}
GAS_FALLBACK_GWEI={'ethereum':15.0,'polygon':30.0,'robinhood':0.05,'base':0.02,'arbitrum':0.02,'optimism':0.02,'unichain':0.01,'worldchain':0.01,'soneium':0.01,'ink':0.01,'zora':0.01,'megaeth':0.01,'tempo':0.01,'arc':0.01,'bnb':1.0,'avalanche':25.0,'celo':5.0,'gnosis':1.0,'sonic':1.0,'linea':0.05,'scroll':0.05,'taiko':0.05,'mantle':0.05,'monad':1.0,'sei':1.0,'xlayer':0.1,'lens':1.0}
tok_usd={}
for x in now.values():
    for i in (0,1):
        try:
            pr=float(x[f't{i}_price'])
            if pr>0:tok_usd[x[f'token{i}']]=pr
        except Exception:pass
NATIVE_SYMS={'ethereum':['WETH','ETH'],'optimism':['WETH','ETH'],'base':['WETH','ETH'],'arbitrum':['WETH','ETH'],'zksync':['WETH','ETH'],'worldchain':['WETH','ETH'],'unichain':['WETH','ETH'],'ink':['WETH','ETH'],'linea':['WETH','ETH'],'scroll':['WETH','ETH'],'taiko':['WETH','ETH'],'zora':['WETH','ETH'],'soneium':['WETH','ETH'],'megaeth':['WETH','ETH'],'robinhood':['WETH','ETH'],'boba':['WETH','ETH'],'polygon':['WPOL','POL','WMATIC','MATIC'],'bnb':['WBNB','BNB'],'avalanche':['WAVAX','AVAX'],'celo':['CELO','WCELO'],'gnosis':['WXDAI','XDAI'],'sonic':['WS','S'],'xlayer':['WOKB','OKB'],'monad':['MON'],'hyperevm':['WHYPE','HYPE'],'mantle':['WMNT','MNT'],'sei':['WSEI','SEI'],'filecoin':['WFIL','FIL'],'moonbeam':['WGLMR','GLMR'],'lens':['GHO','WGHO'],'arc':['USDC'],'tempo':['USD'],'elysium':['WHYPE','HYPE']}
NATIVE_FALLBACK={'ethereum':3400.0,'polygon':0.5,'bnb':600.0,'avalanche':30.0,'celo':0.5,'gnosis':1.0,'sonic':0.5,'xlayer':50.0,'monad':0.1,'hyperevm':25.0,'mantle':0.8,'sei':0.3,'filecoin':3.0,'moonbeam':0.15,'lens':1.0,'arc':1.0,'tempo':1.0,'elysium':25.0}
def native_usd(chain):
    if chain=='polygon':return float(next((tok_usd[k] for k in NATIVE_SYMS['polygon'] if tok_usd.get(k)),0) or 0.5)
    if chain in NATIVE_SYMS:
        for sym in NATIVE_SYMS[chain]:
            if tok_usd.get(sym):return float(tok_usd[sym])
    return float(NATIVE_FALLBACK.get(chain,tok_usd.get('ETH') or tok_usd.get('WETH') or 3400.0))
def gas_gwei(chain):
    fb=GAS_FALLBACK_GWEI.get(chain,1.0)
    for url in GAS_RPCS.get(chain,[]):
        try:
            req=urllib.request.Request(url,data=json.dumps({'jsonrpc':'2.0','id':1,'method':'eth_gasPrice','params':[]}).encode(),headers={'Content-Type':'application/json','User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=5) as r:res=json.loads(r.read())
            return max(int(res['result'],16)/1e9,1e-6),'live'
        except Exception:continue
    return fb,'fallback'
gas={}
for ch in sorted(set(x['chain'] for x in now.values())):
    gw,src=gas_gwei(ch);gas[ch]=dict(gwei=round(gw,4),src=src,native_usd=round(native_usd(ch),2))
def gas_cost(chain,proto,is_hook):
    units=HOOK_UNITS if is_hook else GAS_UNITS.get(proto,140000)
    return round(units*gas[chain]['gwei']*1e-9*GAS_BUFFER*gas[chain]['native_usd']+L2_FEE_USD.get(chain,0.0),4)
def gfmt(g):return ('$%.4f'%g) if g<0.01 else ('$%.2f'%g)
def claim_advice(f,lam,apy,out_of_range,g):
    r=dict(fees=round(f,2),gas=g,ratio=None,apy=None if apy is None else round(apy,1),lam=None if lam is None else round(lam,4),target=None,topt=None,days=None,action='wait',label='Wait',why='')
    if g and g>0:r['ratio']=round(f/g,1)
    if f<=0:
        r.update(action='empty',label='Nothing to collect',why='No unclaimed fees on this position yet.');return r
    if out_of_range:
        r.update(label='Wait — out of range',why='The price is outside the range, so no fees are arriving. Collect only when you close or reposition — the claim rides along with that transaction.');return r
    if lam is None or apy is None or apy<=0 or lam<=0:
        r.update(label='Wait — no clean fee window',why='No clean 24-hour or 7-day fee reading yet (new position or liquidity changed). Judge again after a full day of readings.');return r
    rc=math.log1p(apy/100.0)
    topt=math.sqrt(730.0*g/(rc*lam));fopt=lam*topt;target=max(CLAIM_MARGIN*g,fopt)*CLAIM_CLEAR
    r.update(target=round(target,2),topt=round(topt,1))
    if f>=target:
        r.update(action='collect',label='Collect now',why=f'Fees are ${f:.2f} — {f/g:,.0f}× the ~{gfmt(g)} gas to collect, past the ${target:.2f} threshold. Collect and re-deposit so it compounds; the extra fee income repays gas in about {g/(f*rc/365):.1f} days.')
    else:
        days=max(1,math.ceil((target-f)/lam));r.update(days=days,label=f'Wait ~{days} day'+('s' if days>1 else ''),why=f'Fees are ${f:.2f} vs ~{gfmt(g)} gas ({f/g:,.0f}×). The threshold is ${target:.2f} — about {days} day'+('s' if days>1 else '')+f' away at the current ${lam:.2f}/day pace.')
    return r

pairs=[];hist=[]
for k,x in now.items():
    assert re.fullmatch('[a-z0-9:]+',k) and all(re.fullmatch('[A-Za-z0-9.]+',x[t]) for t in ('token0','token1'))
    s=stats[k];chain=names.get(x['chain'],x['chain'].title());w={label:z for label,ts in periods.items() if (z:=window(k,ts))}
    win=w.get('1d') or w.get('7d');lam=(win['fees']/win['days']) if win and win.get('days') else None;apy=win.get('apy') if win else None
    adv=claim_advice(float(x['f_usd']),lam,apy,status(x)!='In range',gas_cost(x['chain'],x['protocol'],'hooks' in x['pool']))
    pairs.append(dict(key=k,chain=chain,name=x['token0']+'/'+x['token1'],state=status(x),principal=s['principal'],value=float(x['total_usd']),unclaimed=float(x['f_usd']),prices=s['prices'],tokens=s['fees'],amounts=s['amounts'],claimed=None if s['review'] else s['claims'],since=s['at'],ticks=s['ticks'],rangePos=round((s['ticks'][1]-s['ticks'][0])/max(1,s['ticks'][2]-s['ticks'][0]),4),windows=w,claim=adv))
    pi=len(pairs)-1
    for t in times:
        if k not in runs[t]:continue
        y=runs[t][k];hist.append([pi,int((t-datetime(1970,1,1)).total_seconds()),round(float(y['p_usd']),2),round(float(y['f_usd']),2),sig(y['f0_amt']),sig(y['f1_amt']),sig(y['t0_price']),sig(y['t1_price']),1 if y['note'] else 0])
charts={}
chart_periods=dict(periods)
chart_periods['all']=times
for label,ts in chart_periods.items():
    charts[label]=[]
    suffix=[set() for _ in ts];seen=set()
    for i in range(len(ts)-1,-1,-1):suffix[i]=suffix[i+1]|set(runs[ts[i]].keys()) if i+1<len(ts) else set(runs[ts[i]].keys())
    seen=set()
    for i,t in enumerate(ts):
        try:price=btc(runs[t])
        except StopIteration:continue
        # A reading missing coins seen both earlier and later is incomplete, not a loss.
        complete=(seen & suffix[i+1]) <= set(runs[t].keys()) if i+1<len(ts) else True
        seen|=set(runs[t].keys())
        values=[]
        for k in now:
            x=runs[t].get(k)
            valid=x and not ('repaired:' in x['note'] or 'failed' in x['note'])
            if valid and float(x['f_usd'])==0 and any(float(runs[u][k]['f_usd'])>0 for u in ts if u<t and k in runs[u]) and float(now[k]['f_usd'])>0:valid=False
            values.append(float(x['total_usd']) if valid else None)
        total_all=sum(float(x['total_usd']) for x in runs[t].values() if not ('repaired:' in x['note'] or 'failed' in x['note']))
        charts[label].append([int((t-datetime(1970,1,1)).total_seconds()),round(price,2),*[None if v is None else round(v,2) for v in values],(round(total_all,2) or None) if complete else None])
series=[[t.strftime('%H:%M'),round(btc(runs[t]),2),*[round(float(runs[t][k]['total_usd']),2) for k in now]] for t in recent]
closed_claimed=sum(float(v.get('claimed_fees_usd') or 0) for v in cache.values() if v.get('closed'))
# ---- activity log: deposits / withdrawals (liquidity changes), fee claims, opens and closes
evs=[];fmt=lambda d:d.strftime('%Y-%m-%d %H:%M')
for k in cache:
    kt=[t for t in times if k in runs[t]]
    if not kt:continue
    f0=runs[kt[0]][k];ch=names.get(f0['chain'],f0['chain'].title());pn=f0['token0']+'/'+f0['token1'];tid=k.split(':')[-1]
    evs.append(dict(ts=fmt(kt[0]),key=k,chain=ch,pair=pn,tid=tid,type='opened',usd=round(float(f0['p_usd']),2),large=False))
    for i in range(1,len(kt)):
        a=runs[kt[i-1]][k];b=runs[kt[i]][k]
        if b['liquidity']!=a['liquidity']:
            d=float(b['p_usd'])-float(a['p_usd'])
            evs.append(dict(ts=fmt(kt[i]),key=k,chain=ch,pair=pn,tid=tid,type='deposit' if d>0 else 'withdraw',usd=round(abs(d),2),large=abs(d)>=100))
        drop=float(a['f_usd'])-float(b['f_usd'])
        if drop>0.25 and not any(float(runs[u][k]['f_usd'])>=0.8*float(a['f_usd']) for u in kt[i+1:i+3]):
            evs.append(dict(ts=fmt(kt[i]),key=k,chain=ch,pair=pn,tid=tid,type='claim',usd=round(drop,2),large=drop>=100))
    if k not in now:
        nxt=[t for t in times if t>kt[-1]]
        evs.append(dict(ts=fmt(nxt[0]) if nxt else fmt(kt[-1]),key=k,chain=ch,pair=pn,tid=tid,type='closed',usd=round(float(runs[kt[-1]][k]['p_usd']),2),large=float(runs[kt[-1]][k]['p_usd'])>=100))
evs.sort(key=lambda e:e['ts'],reverse=True)
_w=re.search(r'0x[0-9a-fA-F]{40}',report)
wallet=_w.group(0) if _w else ''
data=dict(wallet=wallet,charts=charts,pairs=pairs,asof=end.isoformat()+'Z',btc=btc(now),series=series,hist=hist,closedClaimed=round(closed_claimed,2),events=evs,gas=gas,claimRule=dict(margin=CLAIM_MARGIN,clear=CLAIM_CLEAR,buffer=GAS_BUFFER,units=GAS_UNITS,hook=HOOK_UNITS))
if __name__=='__main__':
    text=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    page=(R/'portfolio.tpl').read_text(encoding='utf8').replace('DATA_HERE',text)
    tmp=R/'Pocket-LP.tmp';tmp.write_text(page,encoding='utf8');tmp.replace(R/'Pocket-LP.html')
    (D/'claim_state.json').write_text(json.dumps(dict(asof=data['asof'],positions={p['key']:dict(name=p['name'],chain=p['chain'],action=p['claim']['action'],label=p['claim']['label'],fees=p['claim']['fees'],gas=p['claim']['gas'],target=p['claim']['target'],ratio=p['claim']['ratio'],days=p['claim']['days'],state=p['state']) for p in pairs}),ensure_ascii=False),encoding='utf8')
    print([(x['name'],list(x['windows'])) for x in pairs])
