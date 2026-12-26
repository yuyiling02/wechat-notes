import os,base64,json,threading,queue,subprocess
from pathlib import Path
from urllib import request,error
import win32crypt
from ai import summary as codex
import tkinter as tk
from tkinter import ttk,messagebox

MODELS={'Codex':None,'DeepSeek Flash':'deepseek-flash','DeepSeek Pro':'deepseek-v4-pro'}
URL='https://api.deepseek.com/chat/completions'
CONFIG=Path(os.environ['LOCALAPPDATA'])/'无限破甲'/'微信摘记'/'ai-settings.json'
def protect(s):
    raw=win32crypt.CryptProtectData(s.encode(),'微信摘记 DeepSeek',None,None,None,1)
    return base64.b64encode(raw).decode('ascii')
def key(cfg):
    try:return win32crypt.CryptUnprotectData(base64.b64decode(cfg['secret']),None,None,None,1)[1].decode()
    except Exception:raise RuntimeError('请在 AI 设置中重新输入 DeepSeek API Key。') from None
def load():
    if not CONFIG.exists():return {'name':'Codex'}
    data=json.loads(CONFIG.read_text(encoding='utf8'))
    if data['name'] not in MODELS:raise ValueError()
    return data
def save(cfg):
    CONFIG.parent.mkdir(parents=True,exist_ok=True)
    tmp=CONFIG.with_suffix('.tmp')
    tmp.write_text(json.dumps(cfg),encoding='utf8')
    tmp.replace(CONFIG)
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def call(cfg,data,testing=False,instructions=None):
    model=MODELS[cfg['name']]
    if not model:
        try:return codex(data,instructions=instructions)
        except (OSError,subprocess.TimeoutExpired):raise RuntimeError('Codex 未响应，请检查安装、登录和网络。') from None
    system=instructions or '请简要概括这段模拟对话。'
    payload={'model':model,'messages':[{'role':'system','content':system},{'role':'user','content':data}],'stream':False,'thinking':{'type':'disabled'},'max_tokens':128 if testing else 4096}
    req=request.Request(URL,json.dumps(payload).encode(),{'Authorization':'Bearer '+key(cfg),'Content-Type':'application/json'})
    try:
        with request.build_opener(NoRedirect).open(req,timeout=120) as r:
            item=json.load(r)['choices'][0]
        if item.get('finish_reason')=='length':raise RuntimeError('DeepSeek 输出过长，请缩短日期范围后重试。')
        result=item['message']['content'].strip()
        if not result:raise ValueError()
        return result
    except error.HTTPError as e:
        reason={400:'请求参数错误',401:'API Key 无效',402:'账户余额不足',403:'访问被拒绝',429:'请求过于频繁',503:'服务繁忙'}.get(e.code,'服务请求失败')
        raise RuntimeError(f'DeepSeek {e.code} · {reason}，请检查设置。') from None
    except (OSError,error.URLError):raise RuntimeError('无法连接 DeepSeek，请检查网络或稍后再试。') from None
    except (KeyError,IndexError,TypeError,ValueError,AttributeError):raise RuntimeError('DeepSeek 返回异常，请稍后重试。') from None

class Settings:
    def __init__(self,root,changed):
        self.root=root
        self.changed=changed
        try:self.cfg=load()
        except Exception:
            self.cfg={'name':'Codex'}
            root.after(500,lambda:messagebox.showwarning('AI 设置','配置读取失败，已暂选 Codex。请重新检查 AI 设置。'))
    @property
    def name(self):return self.cfg['name']
    def summary(self,data,instructions):return call(self.cfg,data,instructions=instructions)
    def open(self):
        win=tk.Toplevel(self.root)
        win.title('AI 设置 · 微信摘记')
        win.transient(self.root)
        win.resizable(False,False)
        frame=ttk.Frame(win,padding=22);frame.pack()
        def line(s,**kw):
            v=ttk.Label(frame,text=s,wraplength=456,**kw);v.pack(anchor='w',pady=4);return v
        line('选择总结模型',font=('Microsoft YaHei UI',14,'bold'))
        name=tk.StringVar(value=self.name)
        choice=ttk.Combobox(frame,textvariable=name,values=list(MODELS),state='readonly',width=42,font=('Microsoft YaHei UI',11))
        choice.pack(fill='x',pady=6)
        info=line('')
        secret=line('DeepSeek API Key')
        entry=ttk.Entry(frame,show='●',width=48,exportselection=False)
        entry.pack(fill='x',ipady=4)
        clear=tk.BooleanVar(value=False)
        remove=ttk.Checkbutton(frame,text='保存时删除已存密钥并切回 Codex',variable=clear)
        remove.pack(anchor='w',pady=6)
        line('密钥用当前 Windows 账户加密保存。Flash 和 Pro 共用密钥。')
        line('测试仅发送一条模拟消息，会消耗少量额度。保存后才切换。')
        note=line('',foreground='#075c56')
        def refresh(*args):
            ds=name.get()!='Codex'
            info.config(text=('官方接口  api.deepseek.com  ·  '+MODELS[name.get()]) if ds else '沿用当前电脑登录的 Codex 账号，无需 API Key。')
            secret.config(text='DeepSeek API Key'+('  ·  已保存，留空沿用' if self.cfg.get('secret') else '  ·  仅 DeepSeek 需要'))
            entry.config(state='normal' if ds else 'disabled')
            if not self.cfg.get('secret'):remove.config(state='disabled')
            note.config(text='')
        choice.bind('<<ComboboxSelected>>',refresh)
        def form():
            cfg=dict(self.cfg,name=name.get())
            if clear.get():return {'name':'Codex'}
            if cfg['name']!='Codex':
                raw=entry.get().strip()
                if raw:
                    if not raw.isascii() or not raw.isprintable() or ' ' in raw:raise RuntimeError('请检查密钥中是否含有空格或非英文字符。')
                    cfg['secret']=protect(raw)
                if not cfg.get('secret'):raise RuntimeError('请先填写 DeepSeek API Key。')
                key(cfg)
            return cfg
        def commit():
            try:
                cfg=form()
                save(cfg)
            except RuntimeError as e:note.config(text=str(e));return
            except Exception:note.config(text='无法加密或保存配置，请检查本机账户权限。');return
            self.cfg=cfg
            self.changed()
            win.destroy()
        def test():
            if clear.get():note.config(text='请先取消删除密钥选项。');return
            try:cfg=form()
            except RuntimeError as e:note.config(text=str(e));return
            except Exception:note.config(text='无法读取设置。');return
            q=queue.Queue()
            def worker():
                try:
                    call(cfg,'模拟消息：小陈将在周一提交计划。',True)
                    q.put(cfg['name']+' 连接成功，点击保存即可使用。')
                except RuntimeError as e:q.put(str(e))
                except Exception:q.put('测试未完成，请检查网络与配置。')
            def poll():
                if q.empty():win.after(150,poll);return
                for b in (testbtn,savebtn,remove):b.config(state='normal')
                choice.config(state='readonly');refresh();note.config(text=q.get())
            note.config(text='正在测试 '+cfg['name']+' …')
            for b in (testbtn,savebtn,choice,entry,remove):b.config(state='disabled')
            threading.Thread(target=worker,daemon=True).start()
            poll()
        row=ttk.Frame(frame);row.pack(fill='x',pady=7)
        testbtn=ttk.Button(row,text='测试连接',command=test);testbtn.pack(side='left')
        savebtn=ttk.Button(row,text='保存设置',command=commit);savebtn.pack(side='right')
        ttk.Button(row,text='取消',command=win.destroy).pack(side='right',padx=6)
        refresh()
        win.grab_set()
