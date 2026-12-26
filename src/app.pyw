from capture import wins,grab,region,read,g
from providers import Settings
import tkinter as tk,threading,queue
from tkinter import ttk,messagebox
from tkinter.scrolledtext import ScrolledText
from PIL import ImageTk
from pathlib import Path
root=tk.Tk()
root.title('微信摘记  |  快速读取与 AI 总结  v1.4')
root.geometry('880x760')
root.minsize(720,550)
bg='#eff5f3'
root.configure(bg=bg)
def label(s,size,fg='#123c37'):
    l=tk.Label(root,text=s,font=('Microsoft YaHei UI',size),bg=bg,fg=fg,anchor='w',justify='left')
    l.pack(fill='x',padx=22,pady=4)
    return l
top=tk.Frame(root,bg=bg)
top.pack(fill='x',padx=22,pady=6)
tk.Label(top,text='微信摘记   /   AI 总结',font=('Microsoft YaHei UI',18),bg=bg,fg='#123c37').pack(side='left')
def changed():
    global allowed
    allowed=False
    badge.config(text=settings.name)
    privacy.config(text='文字识别在本机完成。AI 总结会把识别文字发送给 '+settings.name+'。')
    status.config(text='已选择 '+settings.name+'。')
settings=Settings(root,changed)
from preferences import Preferences
def preferences_changed():
    prefbtn.config(text='总结设置 · '+prefs.name)
    status.config(text='已应用「'+prefs.name+'」。点击「总结原文」即可用现有文字重新生成。')
prefs=Preferences(root,preferences_changed)
def summary(data,phase='final'):
    return settings.summary(data,prefs.prompt(phase))

settingbutton=ttk.Button(top,text='AI 设置',command=settings.open)
settingbutton.pack(side='right')
prefbtn=ttk.Button(top,text='总结设置 · '+prefs.name,command=prefs.open)
prefbtn.pack(side='right',padx=7)
badge=tk.Label(top,text=settings.name,bg=bg,fg='#03665d',font=('Microsoft YaHei UI',11))
badge.pack(side='right',padx=12)
label('先打开目标微信会话，只保留一个微信主窗口展开。最大化微信，扫描时请勿切换会话或滚动。',10)
from tkcalendar import DateEntry
from history13 import scan,date,timedelta
dates=tk.Frame(root,bg=bg)
dates.pack(fill='x',padx=22,pady=5)
def picker(title):
    tk.Label(dates,text=title,bg=bg,font=('Microsoft YaHei UI',10)).pack(side='left')
    d=DateEntry(dates,width=12,locale='zh_CN',date_pattern='yyyy-mm-dd',maxdate=date.today(),font=('Microsoft YaHei UI',10))
    d.pack(side='left',padx=6)
    return d
startdate=picker('开始')
enddate=picker('结束')
def quick(days):
    startdate.set_date(date.today()-timedelta(days=days-1))
    enddate.set_date(date.today())
shortcuts=[]
for n,t in [(1,'今天'),(7,'近7天'),(30,'近30天')]:
    x=ttk.Button(dates,text=t,width=7,command=lambda k=n:quick(k))
    x.pack(side='left',padx=2)
    shortcuts.append(x)
cancel=threading.Event()
progress=queue.Queue()
stop=ttk.Button(dates,text='停止翻页',state='disabled',command=cancel.set)
stop.pack(side='right')
tuning=tk.Frame(root,bg=bg)
tuning.pack(fill='x',padx=22,pady=3)
tk.Label(tuning,text='翻页速度 ×2',bg=bg,font=('Microsoft YaHei UI',10)).pack(side='left')
level=tk.StringVar(value='中')
live=['中']
def change_speed(*_):live[0]=level.get()
level.trace_add('write',change_speed)
for speed_name in ('低','中','高'):
    tk.Radiobutton(tuning,text=speed_name,indicatoron=False,variable=level,value=speed_name,
                   bg='white',fg='#113c35',selectcolor='#9fe2cb',width=5,pady=4,
                   font=('Microsoft YaHei UI',10),relief='flat').pack(side='left',padx=2)
tk.Label(tuning,text='每批上翻上限',bg=bg,font=('Microsoft YaHei UI',10)).pack(side='left',padx=(20,4))
batch=tk.StringVar(value='500')
limit_input=ttk.Spinbox(tuning,from_=1,to=3000,increment=50,width=6,textvariable=batch,font=('Microsoft YaHei UI',10))
limit_input.pack(side='left')
tk.Label(tuning,text='次  ·  到上限可继续，速度可随时切换',bg=bg,fg='#526b66',font=('Microsoft YaHei UI',9)).pack(side='left',padx=6)
def extend(cap,earliest):
    wait=threading.Event()
    result=[]
    progress.put((cap,earliest,wait,result))
    while not wait.wait(.1):
        if cancel.is_set():return False
    return bool(result and result[0]) and not cancel.is_set()
bar=tk.Frame(root,bg=bg)
bar.pack(fill='x',padx=18,pady=7)
status=label('选择日期后点「按日期 AI 总结」，或使用「只读日期范围」先在本地核对。',10,'#03665d')
privacy=label('文字识别在本机完成。AI 总结会把识别文字发送给 '+settings.name+'。',9,'#526b66')
tabs=ttk.Notebook(root)
tabs.pack(fill='both',expand=True,padx=20,pady=8)
def page(title):
    x=ScrolledText(tabs,wrap='word',font=('Microsoft YaHei UI',11),relief='flat',padx=14,pady=12,undo=True)
    tabs.add(x,text=title)
    return x
text=page('  识别原文 · 可编辑  ')
answer=page('  AI 总结  ')
image=tk.Label(tabs,bg='white')
tabs.add(image,text='  读取范围  ')
label('按微信时间标记推断日期，起止两天均包含。图片内文字也可能被识别，请核对原文。',9)
def put(box,s):
    box.delete('1.0','end')
    box.insert('1.0',s)
def value():return text.get('1.0','end-1c').strip()
def clear():
    put(text,'');put(answer,'');image.configure(image='');image.pic=None
    text.edit_reset();answer.edit_reset()
    tabs.select(text);status.config(text='已清空。')
q=queue.Queue()
buttons=[]
def state(busy):
    for b in buttons+shortcuts+[startdate,enddate,settingbutton,prefbtn,limit_input]:b.config(state='disabled' if busy else 'normal')
    text.config(state='disabled' if busy else 'normal')
def task(fn,done):
    state(True)
    def run():
        try:q.put((True,fn()))
        except Exception as e:q.put((False,str(e) if isinstance(e,RuntimeError) else '操作失败，请重新打开微信会话再试。错误类型 '+type(e).__name__))
    threading.Thread(target=run,daemon=True).start()
    def check():
        while not progress.empty():
            event=progress.get()
            if isinstance(event,str):status.config(text=event)
            else:
                cap,earliest,wait,result=event
                try:
                    if not cancel.is_set():
                        decision=messagebox.askyesno('已达到本批上翻上限',f'已上翻 {cap} 次，最早识别日期为 {earliest or "未知"}。还没确认覆盖开始日期。\n\n继续从当前位置上翻吗？选择“否”将结束并保留已识别的范围内文字。')
                        result.append(decision)
                finally:wait.set()
        if q.empty():root.after(100,check);return
        ok,r=q.get();state(False);stop.config(state='disabled')
        if ok:done(r)
        else:status.config(text=r)
    check()
def send():
    data=value()
    if not data:status.config(text='请先读取一段文字。');return

    status.config(text=settings.name+' 正按「'+prefs.name+'」总结，请稍候…')
    put(answer,'')
    def done(result):
        put(answer,result);tabs.select(answer);status.config(text='总结完成。请对照原文核实金额、姓名和日期。')
    def summarize():
        if len(data)<=24000:return summary(data)
        chunks=[]
        pos=0
        while pos<len(data):
            end=min(pos+20000,len(data))
            if end<len(data):
                cut=data.rfind(chr(10),pos+10000,end)
                if cut>pos:end=cut
            chunks.append(data[pos:end])
            pos=end
        notes=[]
        for j,chunk in enumerate(chunks):
            progress.put('正在分段总结 '+str(j+1)+' / '+str(len(chunks)))
            notes.append(summary(chunk,'chunk'))
        return summary(chr(10).join(notes),'merge')
    task(summarize,done)
allowed=False
def approve():
    global allowed
    if not allowed:
        allowed=messagebox.askokcancel('确认使用在线 AI','将把聊天区识别文字发给 '+settings.name+' 在线总结，不发送截图。识别可能包含聊天内图片的文字。\n\n切换模型或重新启动后会再次询问。若要先检查，请取消并选择「只读日期范围」。')
    return allowed
def take(mode):
    handles=wins()
    if len(handles)!=1:
        status.config(text='请展开一个微信主窗口并选中聊天。' if not handles else '有多个微信窗口，请将其他微信主窗口最小化。')
        return
    if mode=='ai' and not approve():return
    h=handles[0]
    before=value() if mode=='add' else ''
    def fetch():
        if wins()!=[h]:raise RuntimeError('微信窗口已变化，请重试。')
        im=grab(h)
        cut=im.crop(region(im))
        lines=read(cut)
        if not lines:raise RuntimeError('未读到文字。请确认微信中有清晰可见的文字消息。')
        return cut,lines
    def done(result):
        cut,lines=result
        cut.thumbnail((max(500,tabs.winfo_width()-10),max(260,tabs.winfo_height()-42)))
        image.pic=ImageTk.PhotoImage(cut);image.config(image=image.pic)
        original=before.splitlines()
        for n in range(min(len(original),len(lines)),0,-1):
            if lines[-n:]==original[:n]:lines=lines[:-n];break
        put(text,'\n'.join(lines+original));put(answer,'');tabs.select(text)
        status.config(text='已读取 '+str(len(lines))+' 行。请检查是否有重复、缺失或识别错误。')
        if mode=='ai':send()
    status.config(text='正在本机识别微信聊天区域…')
    task(fetch,done)
def bydate(ai):
    try:
        cap=int(batch.get())
        if not 1<=cap<=3000:raise ValueError()
    except ValueError:
        status.config(text='上翻上限请填 1 到 3000 之间的整数。');return
    a,b=startdate.get_date(),enddate.get_date()
    if a>b:
        status.config(text='开始日期不能晚于结束日期。');return
    handles=wins()
    if len(handles)!=1:
        status.config(text='请只展开一个微信主窗口，选中要总结的聊天。');return
    if ai and not approve():return
    cancel.clear()
    stop.config(state='normal')
    status.config(text='正在定位最近消息… 读取完成前保留上一份原文。')
    def finish(result):
        data,note,complete=result
        clear();put(text,data);tabs.select(text)
        status.config(text=note+' · 已识别 '+str(len(data))+' 字')
        if cancel.is_set():return
        if ai:
            if not complete and not messagebox.askokcancel('范围可能不完整',note+'。未确认覆盖所选时段，是否仅总结已识别的文字？'):
                return
            send()
    task(lambda:scan(handles[0],a,b,cancel,progress.put,limit=cap,speed=lambda:live[0],extend=extend),finish)
for title,fn in [('按日期 AI 总结',lambda:bydate(True)),('只读日期范围',lambda:bydate(False)),('读取当前屏',lambda:take('local')),('总结原文',lambda:value() and approve() and send()),('清空',clear)]:
    b=tk.Button(bar,text=title,command=fn,bg='white' if buttons else '#07695b',fg='#153b34' if buttons else 'white',font=('Microsoft YaHei UI',10),padx=9,pady=7,relief='flat')
    b.pack(side='left',padx=3);buttons.append(b)
import sys
if '--self-test' in sys.argv:
    root.withdraw()
    try:
        from PIL import Image,ImageDraw,ImageFont
        from history13 import rows
        import os
        im=Image.new('RGB',(640,130),'white')
        ImageDraw.Draw(im).text((30,36),'微信摘记 12345',fill='black',font=ImageFont.truetype(os.path.join(os.environ['WINDIR'],'Fonts','msyh.ttc'),32))
        assert any('12345' in r[1] for r in rows(im,date.today()))
        quick(7)
        assert (enddate.get_date()-startdate.get_date()).days==6
        level.set('高')
        assert live[0]=='高'
        prefs.open()
        root.update_idletasks()
        assert prefs.prompt()
        settings.open()
        root.update_idletasks()
        root.destroy()
    except Exception:
        import traceback
        Path('diagnostic.txt').write_text(traceback.format_exc(),encoding='utf8')
        sys.exit(2)
else:
    root.mainloop()


