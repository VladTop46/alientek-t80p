#!/usr/bin/env python3
"""Build the tested T80P 4.0.5 Russian firmware from the exact stock ATK."""
import os,sys,hashlib
from pathlib import Path
HERE=os.path.dirname(os.path.abspath(__file__)); HOOKS=HERE+'/hooks'
if len(sys.argv)<4: sys.exit('usage: build_ru.py DECODER.py T80P_v405_en.atk OUT_DIR')
DECODER,SRC_ARG,OUT_DIR=sys.argv[1:4]
import struct, importlib.util
spec = importlib.util.spec_from_file_location('atk', DECODER)
atk = importlib.util.module_from_spec(spec); spec.loader.exec_module(atk)
SRC=SRC_ARG; BASE=0x2800
JA_TABLE=0xB7DC; JA_REGION=(0xBBD4,0xBC90)
MENU=["0.Выход","1.Напр","2.Шаг T","3.Сон T","4.Сон вр","5.Ожид","6.Раб U","7.Мощн",
      "8.Ед.изм","9.Язык","10.Повор.","11.Нагр","12.Калиб","13.Сброс","14.Верс"]
raw=Path(SRC).read_bytes()
if hashlib.sha256(raw).hexdigest() != "c6572c35e4fcb87fd03bf788c285e290ba522f659034ef6f5ff57e8f86d03f8a":
    sys.exit("Wrong reference ATK: expected the exact stock T80P 4.0.5 SHA-256.")
Path(OUT_DIR).mkdir(parents=True, exist_ok=True)
plain,(model,chunk,pos,crc)=atk.decode(raw)
assert len(plain)==0xC6E8
buf=bytearray(plain); hdr=bytearray(raw[:32])
enc=lambda s:s.encode('gb2312')

# --- font
upper=list("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ")
glyph_chars=upper+[c.lower() for c in upper]
index=b''.join(enc(c) for c in glyph_chars)
# Exact glyph bytes extracted from the supplied working release.
# See docs/font.md for regeneration and provenance.
glyphs=Path(HERE, "font-8x16.bin").read_bytes()
assert len(glyphs)==66*16

NAME=0xEEE8; HOOK=0xEEF8; IDX=0xEF1C; GLY=IDX+len(index)
hook=open(HOOKS+'/hook.bin','rb').read(); assert HOOK+len(hook)<=IDX
name=enc('Русский')+b'\0'; assert len(name)<=16
ext=name.ljust(16,b'\0')+hook.ljust(IDX-HOOK,b'\0')+index+glyphs
assert BASE+len(buf)==NAME
assert not any(plain[0xed70-BASE:0xed80-BASE])
ext+=open(HOOKS+'/h2.bin','rb').read()
buf+=ext
buf+=b'\0'*((-len(buf))%chunk)
assert BASE+len(buf)<=0xF400, hex(BASE+len(buf))
print('image end',hex(BASE+len(buf)),'glyph base',hex(GLY))

def wr(addr,data): buf[addr-BASE:addr-BASE+len(data)]=data

# --- all localized strings: Russian into zh/tw/ja slots, pooled
import re
MENU={0:"0.Выход",1:"1.Напряжение",2:"2.Шаг темп.",3:"3.Темп. сна",4:"4.Время сна",5:"5.Время ожид.",
      6:"6.Раб. напр.",7:"7.Мощность",8:"8.Ед. темп.",9:"9.Язык",10:"10.Поворот",11:"11.Нагр.пуск",
      12:"12.Калибровка",13:"13.Сброс",14:"14.Версия"}
def grp(tab,k):
    if tab=='menu': return k//15, k%15
    if tab=='e490':
        for lo,n in ((0,3),(12,2),(20,1),(24,3)):
            if lo<=k<lo+4*n and not (lo==0 and False):
                pass
        tbl=[(0,3),(12,2),(20,1),(24,3)]
        # groups: (start,len) with 4 language blocks each of len
        for st,n in tbl:
            if st<=k<st+4*n: return (k-st)//n,(st,(k-st)%n)
    if tab=='e050':
        for st,n in ((0,2),(8,3)):
            if st<=k<st+4*n: return (k-st)//n,(st,(k-st)%n)
    if tab=='e7b8': return k//6,k%6
TABS={'menu':(0xDF28,60),'e490':(0xE490,36),'e050':(0xE050,20),'e7b8':(0xE7B8,24)}
def cs(a):
    i=a-BASE; return bytes(plain[i:plain.index(b'\0',i)+1])
RU={ # (tab, key) -> text ; key = idx within language block
 ('e490',(0,0)):"Готово!",('e490',(0,1)):" Нет ",('e490',(0,2)):" Да ",
 ('e490',(12,0)):"Вход:",('e490',(12,1)):"Темп:",
 ('e490',(20,0)):"Выключение",
 ('e490',(24,0)):"Сон",('e490',(24,1)):"Ожидание",('e490',(24,2)):"Выключение...",
 ('e050',(0,0)):"Вкл",('e050',(0,1)):"Выкл",
 ('e050',(8,0)):"Поворот 0`",('e050',(8,1)):"Поворот 180`",('e050',(8,2)):"Авто",
 ('e7b8',0):"Нет жала",('e7b8',1):"Ошибка NTC",('e7b8',2):"Ошибка ACC",('e7b8',3):"Ошибка жала",
 ('e7b8',4):"Ошибка MOS",('e7b8',5):"Низкое напр.",
}
for k,t in MENU.items(): RU[('menu',k)]=t
# the confirmation dialog has its own Yes/No (ja: ' はい ' / 'いいえ') at e490[9..11]
RU[('e490',(0,0))]="Готово!"
refs={}; ent={}
for tab,(base,n) in TABS.items():
    for k in range(n):
        p=struct.unpack_from('<I',plain,base-BASE+4*k)[0]
        lang,key=grp(tab,k)
        refs.setdefault(p,[]).append(lang); ent[(tab,k)]=(lang,key,p)
codeaddrs={0xe71c,0xe4c0,0xe4e0,0xe4f0}
free=[]
for p,ls in refs.items():
    if all(l in (0,2,3) for l in ls) and p not in codeaddrs: free.append((p,len(cs(p))))
free.sort()
# merge adjacent
merged=[]
for p,l in free:
    if merged and not any(plain[merged[-1][0]+merged[-1][1]-BASE:p-BASE]): merged[-1][1]=p+l-merged[-1][0]
    else: merged.append([p,l])
print('pool',sum(l for _,l in merged),[ (hex(a),l) for a,l in merged])
# need[(tab,lang-independent key)] -> text
texts={}
for (tab,k),(lang,key,p) in ent.items():
    if lang==3:
        texts[(tab,key)]=RU.get((tab,key))
missing=[kk for kk,v in texts.items() if v is None]
print('missing ru text for',missing)
# 'Yes/No' for e490 dialog: ja block (9..11 = Success,Cancel,OK) already covered by (0,*)
uniq=sorted({t for t in texts.values() if t},key=lambda t:(-len(enc(t)),t))
slots=[list(m) for m in merged]
placed={}
for t in uniq:
    b=enc(t)+b'\0'
    c=[sl_ for sl_ in slots if sl_[1]>=len(b)]
    assert c,('no room for',t)
    sl_=min(c,key=lambda x:x[1])
    wr(sl_[0],b); placed[t]=sl_[0]; sl_[0]+=len(b); sl_[1]-=len(b)
for sl_ in slots: wr(sl_[0],b'\0'*sl_[1])
print('left',sum(x[1] for x in slots))
for (tab,k),(lang,key,p) in ent.items():
    if lang in (0,2,3) and texts.get((tab,key)):
        struct.pack_into('<I',buf,TABS[tab][0]-BASE+4*k,placed[texts[(tab,key)]])
# --- CJK descriptor @0xECF8: w=8,h=16,size=2*66,idx,base
wr(0xECF8,struct.pack('<HHHHH',8,16,2*66,IDX,GLY))
# --- hook entry at 0x56BA (original: jal t0,0x3cb0)
assert bytes(buf[0x56BA-BASE:0x56BE-BASE])==bytes.fromhex('efe26fdf')
print('orig entry',bytes(buf[0x56BA-BASE:0x56BE-BASE]).hex())
wr(0x56BA,open(HOOKS+'/j.bin','rb').read())
wr(0x4FB0,open(HOOKS+'/j2.bin','rb').read())
# --- language menu: 2 items (Русский, English)
wr(0x7596,bytes([0x89,0x47]))                       # c.li a5,2  (item count)
pass
assert bytes(buf[0x75AC-BASE:0x75B0-BASE])==bytes.fromhex('37e60000')
wr(0x75AC,struct.pack('<I',0x0000f637))
assert struct.unpack('<I',bytes(buf[0x75B4-BASE:0x75B8-BASE]))[0]==0x02860613
wr(0x75B4,struct.pack('<I',0x00060613|(((NAME-0xF000)&0xFFF)<<20)))
# --- boot animation: always use the full-screen 'non-Chinese' logo (0x354f), whatever the language
# 0x3330 / 0x336a: `c.andi a5,a5,-3` -> `c.li a5,1` so the following `bnez a5` is always taken
for a in (0x3330,0x336a):
    assert bytes(buf[a-BASE:a-BASE+2])==bytes.fromhex('f59b'),hex(a)
    wr(a,bytes([0x85,0x47]))
# --- language name pointer: lui a0,0xf ; addi a0,a0,NAME-0xF000
assert struct.unpack('<I',bytes(buf[0x75C4-BASE:0x75C8-BASE]))[0]==0x0000e537
assert struct.unpack('<I',bytes(buf[0x75CC-BASE:0x75D0-BASE]))[0]==0x04850513
wr(0x75C4,struct.pack('<I',0x0000f537))
wr(0x75CC,struct.pack('<I',0x00050513|(((NAME-0xF000)&0xFFF)<<20)))

struct.pack_into('<I',hdr,0x18,len(buf))
struct.pack_into('<H',hdr,0x16,atk.crc16(bytes(buf)))
payload=b''.join(atk.transform_block(bytes(buf[i:i+chunk]),pos,False) for i in range(0,len(buf),chunk))
out=bytes(hdr)+payload
Path(OUT_DIR, 'T80P_v405_ru.atk').write_bytes(out)
Path(OUT_DIR, 'T80P_v405_ru_decoded.bin').write_bytes(bytes(buf))
print('size',len(out),'crc %04X'%atk.crc16(bytes(buf)))
