"""A fuse progresses through unevenly spaced knots. Position drives both the
two-frame pressure flash and the launch of folded paper from the wrapper."""

import numpy as np

from film import Light,Puffs,Segments
from kits.pyro import api as pyro, grains, rnd


def knots(c):
    n = c["count"]
    i = np.arange(n)
    # Same ignition times and centres as the kit's crackers.
    times = c["t"]+(c["t1"]-c["t"])*(i+.8*rnd.uniform(c["seed"],i,1))/n
    centres = c["pos"]+np.subtract(c["along"],c["pos"])*((i+.5)/n)[:,None]
    return times,centres


def light(c,t,head):
    times,centres = knots(c)
    age = t-times
    i = np.flatnonzero((age>=0)&(age<2/30))
    if not len(i):
        return [Light(head["pos"],np.array([.21,.071,.014]),.12)]
    pulse = (.95+.7*np.sin(33*times[i])+.28*np.sin(77*times[i]))*(1+1.9*rnd.uniform(c["seed"],i,10)**2)
    energy = (.36+1.12*(age[i]<1/30))*pulse
    # Combine coincident charges at their centre of energy.
    return [Light(np.average(centres[i],axis=0,weights=energy),np.array([1.,.53,.205])*energy.sum()*.62,.23)]


def shower(c,t,cam,head):
    times,centres = knots(c)
    metal = pyro.segments([c],t,1/95)
    white = np.linalg.norm(metal.a-metal.b,axis=1)<1.e-6
    metal.one = np.ones(len(metal.r),np.uint8)
    metal.rgb *= np.where(white,.037,.022)[:,None]
    metal.r[white]*=.28
    parts = [metal]
    for i in np.flatnonzero((times<t)&(times>t-.31)):
        n = c["sparks"]
        j = i*n+np.arange(n)
        v = rnd.directions(c["seed"],j,2)*(c["speed"]*(.3+.7*rnd.uniform(c["seed"],j,5)))[:,None]
        life = .34*(.4+.6*rnd.uniform(c["seed"],j,6))
        parts.append(grains.shed(centres[i],v,4.,np.tile([1.2,.3,0.],(n,1)),np.full(n,9.81/4),.25,life,np.full(n,.0011),
                                 [1,.37,.038],[1,.057,.003],np.full(n,.42),t-times[i],.114,1/100,cam.pos,int(i)+37,
                                 most=96,scatter=.16,grain=.00057,metal=.11))
    # Fast fragments strike the stones and come back up, losing energy.
    i = np.flatnonzero((times<t)&(times>t-.48))
    j = np.repeat(i,9)
    k = j*9+np.tile(np.arange(9),len(i))
    age = t-times[j]
    v = rnd.directions(c["seed"],k,16)*6-[0,1.2,6.7]
    hit = (v[:,2]+np.sqrt(v[:,2]**2+19.62*centres[j,2]))/9.81
    def skip(a):
        u = np.maximum(a-hit,0)
        p = centres[j]+v*(a-.4*u)[:,None]
        p[:,2] = np.where(u>0,1.45*u-4.905*u*u,p[:,2]-4.905*a*a)
        return p
    p,q = skip(age),skip(np.maximum(age-.008,0))
    e = rnd.uniform(c["seed"],k,19)*.0007*np.maximum(0,1-age/.48)**1.7
    parts.append(Segments(p,q,e[:,None]*[1,.34,.048],np.full(len(j),.00073),np.ones(len(j),np.uint8)))
    if t>=c["t1"]:
        parts.append(spin(t-c["t1"],head["pos"]))
    return Segments.join(parts)


def spin(age,origin):
    u = np.linspace(0,min(.088,age),175)
    theta = (age-u)*96
    r = .015+u*1.74
    p = origin+np.stack((r*np.cos(theta),r*np.sin(theta),u*.39),axis=1)
    return Segments(p,p-[0,.006,0],(.00042*(1-u/.09)**2)[:,None]*[1,.52,.09],np.full(len(u),.00088),np.ones(len(u),np.uint8))


def smoke(c,t):
    times,centres = knots(c)
    i = np.flatnonzero((t>times)&(t-times<1.6))
    a = t-times[i]
    pos = centres[i]+rnd.directions(c["seed"],i,27)*np.sqrt(a[:,None])*.54+a[:,None]*[.31,.11,.58]
    return Puffs(pos,.045+.69*np.sqrt(a),.31*(1-a/1.6),i+81.)


