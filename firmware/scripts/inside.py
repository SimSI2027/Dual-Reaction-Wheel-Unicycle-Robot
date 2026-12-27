# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Inside the front-to-back law, tick by tick, on one simulated robot (F14). No robot.

    python firmware/scripts/inside.py 93003 now [second] [ticks]       # ROBOT_WORSE=shaky, PATTERN="F14: a stand", SLOW=30 for 3 s from second 30 on

Builds the firmware with FW_SIM_DEBUG (control.c then keeps the law's push, the command, the belt's gap as believed, how firm it holds, the wheel as believed,
lean, rate, place, the kick's tick, what the prediction counts, the learnt kick and the trim), plays the pattern in the room of flight 4 and prints a strip
of the seconds that shake ('#', as shake.py counts them) and one window of every value.
"""

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("firmware/scripts", "firmware/tests/model", "firmware/tests")]
import monte_carlo  # noqa: E402
import room  # noqa: E402
import rule13  # noqa: E402

entry=sys.argv[2]
lib = rule13.library_of(entry+(',' if ':' in entry else ':')+'FW_SIM_DEBUG=1')
room.prepare(lib)
fw=monte_carlo.FIRMWARE[0]
dbg=(ctypes.c_float*16).in_dll(fw.lib,'control_debug')
log=[]
tick0=fw.tick
def tick(*a,**k):
    r=tick0(*a,**k); log.append(list(dbg[:12])); return r
fw.tick=tick
num=int(sys.argv[1])
rec,_,_=room.played((os.environ.get("PATTERN","F14: a stand"),num,'now','flight4'))
runs=rec.runs(); i0=round(runs[0][0]/0.005)
L=np.array(log)[i0:]; cmd=np.array(rec.cmd,float)[i0:]; counts=np.array(rec.counts,float)[i0:]; est=np.array(rec.estimate,float)[i0:]
n=(len(cmd)//8)*8
c=-cmd[:n,2].reshape(-1,8).mean(axis=1); d=counts[:n,2].reshape(-1,8).mean(axis=1)
turned=np.r_[0,(np.sign(c[1:])*np.sign(c[:-1])<0)&(np.abs(np.diff(c))>=700)]
strip=''.join('#' if turned[25*s:25*s+25].sum()>=6 else '.' for s in range(len(c)//25))
print(strip)
s=int(sys.argv[3]) if len(sys.argv)>3 else strip.find('###')
i=s*200+40; N=int(sys.argv[4]) if len(sys.argv)>4 else 50
print('second',s,' kick',L[i,10],'trim',L[i,11])
for name,arr,fmt in (('pitch',est[i:i+N,1],'{:.2f}'),('motor',counts[i:i+N,2],'{:.0f}'),('cmd',-cmd[i:i+N,2],'{:.0f}'),('push',L[i:i+N,0],'{:.0f}'),('u',L[i:i+N,1],'{:.0f}'),('gap',L[i:i+N,2],'{:.1f}'),('firm',L[i:i+N,3],'{:.1f}'),('wheel',L[i:i+N,4],'{:.1f}'),('lean',L[i:i+N,5],'{:.2f}'),('rate',L[i:i+N,6],'{:.0f}'),('pos',L[i:i+N,7],'{:.0f}'),('kick',L[i:i+N,8],'{:.0f}'),('asked',L[i:i+N,9],'{:.0f}')):
    print(f"{name:6s}",' '.join(fmt.format(x) for x in arr))
if os.environ.get('SLOW'):
    i=int(os.environ['SLOW'])*200; N=600; k=6
    print('slow view from', i/200,'s every',k,'ticks')
    place=np.cumsum(counts[:,2])
    for name,arr,fmt in (('pitch',est[i:i+N:k,1],'{:.2f}'),('place',place[i:i+N:k]-place[i],'{:.0f}'),('motor',[counts[j:j+k,2].sum() for j in range(i,i+N,k)],'{:.0f}'),('cmd',[-cmd[j:j+k,2].mean() for j in range(i,i+N,k)],'{:.0f}'),('push',[L[j:j+k,0].mean() for j in range(i,i+N,k)],'{:.0f}'),('gap',L[i:i+N:k,2],'{:.0f}'),('firm',L[i:i+N:k,3],'{:.1f}'),('lean',L[i:i+N:k,5],'{:.2f}'),('rate',[L[j:j+k,6].mean() for j in range(i,i+N,k)],'{:.0f}'),('pos',L[i:i+N:k,7],'{:.0f}'),('kick',[L[j:j+k,8].max() for j in range(i,i+N,k)],'{:.0f}'),('trim',L[i:i+N:k,11],'{:.2f}')):
        print(f"{name:6s}",' '.join(fmt.format(x) for x in arr))
