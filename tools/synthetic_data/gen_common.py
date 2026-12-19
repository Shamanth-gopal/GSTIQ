CH="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
def gstin(b):
    s=0
    for i,c in enumerate(b):
        p=CH.index(c)*(1 if i%2==0 else 2); s+=p//36+p%36
    return b+CH[(36-s%36)%36]
