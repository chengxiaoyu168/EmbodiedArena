"""Orthographic CPU replay of MuJoCo geoms. No graphics context required."""
import numpy as np
import mujoco
from PIL import Image, ImageDraw


def recorder(ep, w, h):
    scale=2
    W,H=w*scale,h*scale
    proj=np.array([[1,.08],[-.12,-.53],[0,-.844]])*W/12.1
    origin=np.array([W*.5,H*.56])-np.array([5,5,0])@proj
    bg=Image.new("RGB",(W,H),"#c8d5db")
    d=ImageDraw.Draw(bg)
    for i in range(10):
        for j in range(10):
            pts=(np.array([[i,j,0],[i+1,j,0],[i+1,j+1,0],[i,j+1,0]])@proj+origin).tolist()
            d.polygon(list(map(tuple,pts)),fill="#e9edef" if (i+j)%2 else "#e5eaec",outline="#c8d5db")
    mesh=[]
    for i in range(ep.model.ngeom):
        g=ep.model.geom(i)
        color=np.array(g.rgba[:3])*232+14
        x,y,z=g.size
        if g.type[0]==mujoco.mjtGeom.mjGEOM_PLANE:
            continue
        if g.type[0]==mujoco.mjtGeom.mjGEOM_BOX:
            rim=[[-x,-y],[x,-y],[x,y],[-x,y]]
        else:
            z=y or x
            rim=[[x*np.cos(t),x*np.sin(t)] for t in np.arange(16)*np.pi/8]
        n=len(rim)
        v=np.array([[a,b,c] for c in [-z,z] for a,b in rim])
        faces=[[j,(j+1)%n,(j+1)%n+n,j+n] for j in range(n)]+[list(range(n,2*n)),list(reversed(range(n)))]
        mesh.append((i,v,faces,color))
    trail=[]
    depth=np.cross(proj[:,1],proj[:,0])
    depth/=np.linalg.norm(depth)
    def frame():
        pic=bg.copy()
        d=ImageDraw.Draw(pic)
        trail.append(tuple(np.r_[ep.pos_w(),0]@proj+origin))
        if len(trail)>1:
            d.line(trail,fill="#098682",width=6)
        faces=[]
        for i,v,indices,color in mesh:
            p=v@ep.data.geom_xmat[i].reshape(3,3).T+ep.data.geom_xpos[i]
            xy=p@proj+origin
            for ix in indices:
                face=xy[ix]
                a,b=face[1]-face[0],face[2]-face[0]
                if a[0]*b[1]-a[1]*b[0]>=0:
                    continue
                shade=1 if len(ix)>4 or ix==indices[-2] else (.72 if abs(a[0])>abs(a[1]) else .55)
                faces.append((float((p[ix]@depth).mean()), list(map(tuple,face.tolist())),tuple((color*shade).astype(int))))
        for _,poly,col in sorted(faces,key=lambda f:f[0]):
            d.polygon(poly,fill=col)
        x,y=trail[-1]
        d.ellipse((x-33,y-24,x+33,y+18),outline="#007f79",width=4)
        return np.asarray(pic.resize((w,h),Image.Resampling.LANCZOS))
    return frame
