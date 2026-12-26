import ctypes as c,win32gui as g,win32ui as u,win32process,psutil
from PIL import Image
import numpy as np
c.windll.user32.SetProcessDPIAware()
def wins():
    result=[]
    def test(h,_):
        if g.IsWindowVisible(h) and not g.IsIconic(h) and g.GetWindowText(h) in ('微信','Weixin','WeChat') and psutil.Process(win32process.GetWindowThreadProcessId(h)[1]).name().lower()=='weixin.exe':
            result.append(h)
    g.EnumWindows(test,None)
    return result
def grab(h):
    _,_,w,t=g.GetClientRect(h)
    dc=g.GetDC(h); a=u.CreateDCFromHandle(dc); b=a.CreateCompatibleDC(); m=u.CreateBitmap()
    m.CreateCompatibleBitmap(a,w,t);old=b.SelectObject(m)
    try:
        if not c.windll.user32.PrintWindow(h,b.GetSafeHdc(),3):raise RuntimeError('微信窗口抓取失败')
        return Image.frombytes('RGB',(w,t),m.GetBitmapBits(True),'raw','BGRX')
    finally:
        b.SelectObject(old);b.DeleteDC();a.DeleteDC();g.ReleaseDC(h,dc);g.DeleteObject(m.GetHandle())

def region(im):
    a=np.asarray(im.convert('L'),dtype=np.int16)
    t,w=a.shape
    def borders(b):
        return np.flatnonzero(np.mean(abs(np.diff(b,axis=1))>4,axis=0)>.9)
    # A sidebar divider persists through the header and the message list.
    x=borders(a[max(42,t//10):int(.85*t),:])
    left=[int(i) for i in x if 185<i<w*.64]
    if not left:
        raise RuntimeError('未找到会话列表分隔线，请最大化微信主窗口。')
    L=max(left)+5
    # Confirm a horizontal divider reaches both margins. Long message bubbles
    # may cover the centre and right of the chat but never span both edges.
    panel=a[:,L+22:w-32]
    delta=np.abs(np.diff(panel,axis=0))>4
    strong=(delta.mean(axis=1)>.94)&(delta[:,:28].mean(axis=1)>.8)&(delta[:,-28:].mean(axis=1)>.8)
    y=np.flatnonzero(strong)
    top=[int(i) for i in y if 50<i<min(230,t*.32)]
    bottom=[int(i) for i in y if .40*t<i<t-57]
    if not top or not bottom:
        raise RuntimeError('未识别到输入框或标题分隔线，请最大化微信并收起右侧面板。')
    return L,max(top)+4,w-13,min(bottom)-4
engine=None
def read(im):
    global engine
    if engine is None:
        from rapidocr_onnxruntime import RapidOCR
        engine=RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
    results,_=engine(np.asarray(im)[:,:,::-1].copy())
    return [s.strip() for b,s,p in (results or []) if p>.60 and s.strip()]
