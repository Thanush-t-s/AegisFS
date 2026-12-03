"""Generate a small original shield ICO; no external imaging library required."""
import struct, zlib
from pathlib import Path
S = 256
polys = [([(128,12),(226,48),(226,116),(218,151),(200,181),(174,208),(128,244),(82,208),(56,181),(38,151),(30,116),(30,48)], (41,44,73,255)),
         ([(128,36),(202,63),(202,116),(195,144),(179,169),(157,192),(128,219),(99,192),(77,169),(61,144),(54,116),(54,63)], (184,201,244,255)),
         ([(82,127),(112,157),(175,90),(188,103),(112,183),(68,140)], (41,44,73,255))]
def inside(x,y,points):
    result=False
    j=len(points)-1
    for i,(xi,yi) in enumerate(points):
        xj,yj=points[j]
        if (yi>y)!=(yj>y) and x < (xj-xi)*(y-yi)/(yj-yi)+xi: result=not result
        j=i
    return result
rows=[]
for y in range(S):
    row=bytearray([0])
    for x in range(S):
        color=(0,0,0,0)
        for points,c in polys:
            if inside(x+0.5,y+0.5,points): color=c
        row.extend(color)
    rows.append(bytes(row))
def chunk(kind,data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',S,S,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b'')
ico=struct.pack('<HHH',0,1,1)+struct.pack('<BBBBHHII',0,0,0,0,1,32,len(png),22)+png
Path(__file__).with_name('icon.ico').write_bytes(ico)
