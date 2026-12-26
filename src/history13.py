from capture import *
import cv2,time,re
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
def wheel(h,box,n):
    x,y=g.ClientToScreen(h,((box[0]+box[2])//2,(box[1]+box[3])//2))
    g.PostMessage(h,0x20a,((120*n)&65535)<<16,(x&65535)|((y&65535)<<16))
def shift(prev,cur):
    def gray(im):
        a=np.asarray(im.convert('L'))[:,15:-18]
        return cv2.resize(a,(360,len(a)),interpolation=cv2.INTER_AREA)
    a,b=gray(prev),gray(cur)
    H=len(a)
    if np.mean(cv2.absdiff(a,b))<.13:return 0
    vals=[]
    for start,end in [(5,H//4),(H//5,H//2),(H//2,3*H//4),(12,H//2)]:
        part=a[start:end]
        if part.std()<2: continue
        m=cv2.matchTemplate(b[start:],part,cv2.TM_CCOEFF_NORMED).ravel()
        vals.append((float(m.max()),int(m.argmax())))
    if not vals or max(vals)[0]<.78:return None
    return max(vals)[1]

from functools import lru_cache
@lru_cache(maxsize=1)
def ocr():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
def parse(s,today):
    s=re.sub(r'\s','',s).replace('：',':').replace('星期','周').replace('礼拜','周')
    m=re.fullmatch(r'(.*?)(?:上午|下午|凌晨|晚上|中午|早上|傍晚)?(?:[01]?\d|2[0-3]):[0-5]\d',s)
    if m:s=m[1]
    if not s and m:return today
    if s in ('今天','昨天','前天'):return today-timedelta(days=['今天','昨天','前天'].index(s))
    if re.fullmatch('周[一二三四五六日天]',s):
        return today-timedelta(days=(today.weekday()-'一二三四五六日'.index(s[1].replace('天','日')))%7 or 7)
    a=re.fullmatch(r'(?:(20\d\d)[年./-])?(\d{1,2})[月./-](\d{1,2})日?(?:周[一二三四五六日天])?',s)
    if a:
        try:
            d=date(int(a[1] or today.year),int(a[2]),int(a[3]))
            if not a[1] and d>today:d=d.replace(year=d.year-1)
            return d
        except ValueError:pass
def rows(im,today):
    data,_=ocr()(np.array(im)[:,:,::-1].copy())
    out=[]
    for b,s,p in data or []:
        if p<.56 or not s.strip():continue
        x,y=np.mean(b,axis=0)
        mid=abs(x-im.width/2)<max(32,im.width*.045)
        stamp=parse(s,today) if mid else None
        if mid and not stamp and re.search(r'\d[:：]\d|月\d+日|昨天|星期|周[一二三四五六日]',s):
            stamp=False
        out.append((round(y),s.strip(),stamp))
    return sorted(out)
def select(lines,start,end):
    current=None; result=[];bad=0;last=None
    for _,s,day in lines:
        if day is not None:
            if day and last and day<last:raise RuntimeError('检测到时间顺序异常，已停止。请确认微信没有切换会话。')
            if day:last=day
            current=day
            if day is False:bad+=1
            continue
        if current and start<=current<=end:
            if not result or result[-1][0]!=current:result.append((current,[]))
            result[-1][1].append(s)
    return '\n\n'.join(str(d)+'\n'+'\n'.join(items) for d,items in result),bad
# Wheel events per batch, event interval, settle delay, frame check, max viewport fraction
# 2x target cadence. Retain the same overlap between consecutive OCR frames.
PROFILES={'低':(2,.0325,.115,.04,.32),'中':(3,.0225,.07,.03,.48),'高':(5,.0175,.0475,.0225,.65)}
def scan(h,start,end,stop,report,limit=500,speed=lambda:'中',extend=None):
    today=date.today()
    def guard():
        if stop.is_set():raise RuntimeError('已停止读取，没有发送给 AI。')
        if wins()!=[h]:raise RuntimeError('微信窗口已变化，已停止读取。')
    guard()
    first=grab(h);box=region(first)
    def title(im):
        # Anchor on the top bar instead of the last row of a pinned announcement.
        a=np.array(im.crop((box[0]+10,0,min(box[0]+560,box[2]-110),min(108,box[1]-6))).convert('L'))
        return a
    ref=title(first)
    seams=np.flatnonzero((np.abs(np.diff(ref.astype(np.int16),axis=0))>5).mean(axis=1)>.8)
    y0=next((int(y)+3 for y in seams if 20<y<55),max(0,min(36,box[1]-52)))
    y1=min(y0+49,box[1]-8)
    header=ref[y0:y1]
    def snap():
        cause='微信窗口大小变化'
        for attempt in range(3):
            guard()
            frame=grab(h)
            if frame.size!=first.size:break
            diff=cv2.absdiff(header,title(frame)[y0:y1])
            if np.count_nonzero(diff>35)>max(30,header.size*.002):
                cause='检测到会话标题变化'
            else:
                try: candidate=region(frame)
                except RuntimeError: candidate=None
                if candidate and max(abs(box[j]-candidate[j]) for j in (0,2,3))<=3 and abs(box[1]-candidate[1])<=66:
                    panel=frame.crop(box)
                    # A pinned banner can open above the messages during wheel events.
                    skip=candidate[1]-box[1]
                    if skip>0:panel.paste((250,250,250),(0,0,panel.width,skip))
                    return panel
                cause='聊天区边界持续变化，请检查置顶栏或输入框高度'
            if attempt<2:stop.wait(.15)
        raise RuntimeError(cause+'，已停止，未发送数据。')
    def move(direction,n):
        _,interval,settle,poll,_=PROFILES[speed()]
        for _ in range(n):
            guard();wheel(h,box,direction);stop.wait(interval)
        stop.wait(settle)
        a=snap()
        for _ in range(10):
            stop.wait(poll)
            b=snap()
            if np.mean(cv2.absdiff(np.asarray(a.convert('L')),np.asarray(b.convert('L'))))<.12:
                return b
            a=b
        return a
    cur=first.crop(box)
    for i in range(max(limit,500)):
        report('正在定位最近消息 · '+str(i+1))
        new=move(-1,PROFILES[speed()][0]+1)
        if shift(new,cur)==0:break
        cur=new
    else:raise RuntimeError('未能定位到最新消息，请检查微信窗口。')
    from collections import deque
    lines=deque()
    height=cur.height
    earliest=None;offset=0;page=0;cap=limit
    reason='达到上翻上限';reached=False;rate=105
    def steps():
        n,_,_,_,fraction=PROFILES[speed()]
        return max(1,min(n,int(height*fraction/rate+.35)))
    def commit(extra,edge):
        nonlocal earliest
        for y,s,d in reversed(extra):
            if y>=edge:continue
            lines.appendleft((y-offset,s,d))
            if d and (earliest is None or d<earliest):earliest=d
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            delta=0;edge=height+1
            pending=pool.submit(rows,cur,today)
            while True:
                report(f'{speed()}速 · 上翻 {page}/{cap} 次'+(' · 最早 '+str(earliest) if earliest else ' · 正在识别时间'))
                new=None;count=steps()
                try:
                    guard()
                    if page<cap and not pending.done():
                        new=move(1,count)
                finally:
                    extra=pending.result()
                    offset+=delta
                    if page:
                        while lines and lines[0][0]+offset<edge:lines.popleft()
                    commit(extra,edge)
                if earliest and earliest<start:
                    reached=True;reason='已跨过开始日期';break
                if page>=cap:
                    if not extend or not extend(cap,earliest):break
                    cap+=limit
                    guard();snap()
                if new is None:new=move(1,count)
                delta=shift(cur,new)
                if delta==0:
                    stop.wait(.45)
                    new=move(1,1);delta=shift(cur,new);count=1
                    if delta==0:
                        reason='无法继续上翻，可能已到顶部';break
                if delta is None or delta>height-55:
                    report('正在核对画面重叠，减小步幅重试…')
                    stop.wait(.32)
                    new=snap();delta=shift(cur,new)
                    for _ in range(max(0,count-1)):
                        if delta is not None and delta<=height-55:break
                        new=move(-1,1);delta=shift(cur,new)
                    rate=min(220,rate*1.45)
                    if delta is None or not 0<delta<=height-55:
                        reason='画面重叠不足，请用低速重试';break
                else:
                    rate=max(80,min(230,.65*rate+.35*delta/count))
                edge=delta+min(70,(height-delta)//2)
                cur=new;page+=1
                strip=new.crop((0,0,new.width,min(height,edge+56)))
                pending=pool.submit(rows,strip,today)
        guard()
    except Exception as e:
        reached=False
        reason=str(e) if isinstance(e,RuntimeError) else '读取中断：'+type(e).__name__
        if not lines:raise RuntimeError(reason) from None
    try:data,bad=select(lines,start,end)
    except RuntimeError:
        # Keep only the recent, chronologically consistent portion.
        tail=deque();last=None
        for r in reversed(lines):
            if r[2] and last and r[2]>last:break
            if r[2]:last=r[2]
            tail.appendleft(r)
        data,bad=select(tail,start,end)
        reached=False;reason='日期顺序异常，仅保留可确认部分'
    if not data:raise RuntimeError(reason+'。没有识别到指定日期的文字，未发送。')
    note=f'{reason} · 上翻 {page} 次'+('，跳过不清晰时间段' if bad else '')
    return data,note,reached and not bad
