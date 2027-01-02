import numpy as np


def arrays(g):
    v,t,q,mt,mq,_ = g.arrays()
    return v,np.vstack([t,q[:,[0,1,2]],q[:,[0,2,3]]]).astype('i'),np.r_[mt,mq,mq].astype('i')
