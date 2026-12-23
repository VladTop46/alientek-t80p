"""Port of the reference ATK updater for validated T80P V4.0 images."""
import struct
from pathlib import Path
from firmware import crc16_modbus, validated_image

DEVICE = struct.Struct('<16sHHHH12sHBB')

def encode(command, sequence, payload=b''):
    if len(payload)>58: raise ValueError('HID payload exceeds 58 bytes')
    body=bytes((251,command,sequence,len(payload)))+payload
    return b'\0'+(body+struct.pack('<H',crc16_modbus(body))).ljust(64,b'\0')

def decode(report, command, sequence):
    raw=bytes(report)
    if len(raw)==65 and raw[0]==0: raw=raw[1:]
    if len(raw)<6: raise ValueError('Short HID response')
    n=raw[3]; end=4+n
    if n>58 or len(raw)<end+2: raise ValueError('Invalid HID response length')
    if crc16_modbus(raw[:end])!=int.from_bytes(raw[end:end+2],'little'): raise ValueError('Response CRC mismatch')
    # The reference does not validate these fields. Fail closed if our assumption is wrong.
    if raw[1]!=command or raw[2]!=sequence: raise ValueError(f'Unexpected response command/sequence: {raw[:4].hex()}')
    return raw[4:end]

def model_string(raw):
    return bytes(x for x in raw if x not in (0,255)).decode('ascii')

def device_info(exchange):
    payload=exchange(16,0,b'')
    if len(payload)<DEVICE.size: raise ValueError('Incomplete device information')
    model,hw,app,boot,area,sn,year,month,day=DEVICE.unpack_from(payload)
    return dict(model=model_string(model),hw=hw,app=app,boot=boot,area=area,serial=sn.hex(),date=f'{year:04}-{month:02}-{day:02}')

def load_firmware(path):
    return validated_image(Path(path).read_bytes())

# Backward-compatible name for scripts using v0.4.
load_stock = load_firmware

def flash(exchange, stock, progress=lambda n,total:None):
    header,payload,chunk=stock
    if validated_image(header+payload) != (header,payload,chunk):
        raise ValueError("Invalid image tuple")
    info=device_info(exchange)
    if info['model']!='ATK-PTT80P' or info['area']!=187: raise ValueError('Expected T80P already in bootloader (run_area=187)')
    def ack(cmd,seq=0,data=b''):
        result=exchange(cmd,seq,data)
        if not result or result[0]!=1: raise RuntimeError(f'Device rejected command {cmd:#x}, sequence {seq}')
    ack(17,data=header); ack(18)
    for i,offset in enumerate(range(0,len(payload),chunk)):
        part=payload[offset:offset+chunk]
        # Do not retry an ambiguous timeout: duplicate-write semantics are unverified.
        ack(19,i%256,part)
        progress(offset+len(part),len(payload))
    ack(20)
    return info

class HidSession:
    def __init__(self,path): self.path=path
    def __enter__(self):
        import hid
        self.dev=hid.device(); self.dev.open_path(self.path); return self
    def __exit__(self,*args): self.dev.close()
    def exchange(self,command,sequence,payload):
        packet=encode(command,sequence,payload)
        if self.dev.write(packet)!=len(packet): raise IOError('Short HID write')
        reply=self.dev.read(64,1500)
        if not reply: raise TimeoutError(f'No response to command {command:#x}')
        return decode(reply,command,sequence)
