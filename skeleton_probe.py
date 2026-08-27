import cv2
import numpy as np
from pathlib import Path

IMG = Path('/Users/claudeschneider/Library/Application Support/Hermes/composer-images/composer_2026-07-18_07-05-34-019_a26a33.png')
OUT = Path('/Users/claudeschneider/Documents/Projects/git-ai/personal/vancouver-solar-system/skeleton_debug.png')
MASK = Path('/Users/claudeschneider/Documents/Projects/git-ai/personal/vancouver-solar-system/skeleton_mask.png')

def make_mask(img_bgr):
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    mask1 = cv2.inRange(hsv, np.array([0, 70, 90]), np.array([25, 255, 255]))
    mask2 = cv2.inRange(hsv, np.array([170, 70, 90]), np.array([179, 255, 255]))
    mask = cv2.bitwise_or(mask1, mask2)
    mask[:205, :] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2,2), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5,5), np.uint8))
    num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros_like(mask)
    comps=[]
    for i in range(1,num):
        x,y,w,h,area=stats[i]
        if area>180: comps.append((area,i,x,y,w,h))
    for area,i,*_ in sorted(comps, reverse=True)[:8]:
        keep[labels==i]=255
    keep=cv2.dilate(keep,np.ones((3,3),np.uint8),iterations=1)
    keep=cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((7,7),np.uint8))
    return keep

def skeletonize(img):
    img=(img>0).astype(np.uint8)*255
    skel=np.zeros(img.shape,np.uint8)
    element=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    while True:
        eroded=cv2.erode(img,element)
        temp=cv2.dilate(eroded,element)
        temp=cv2.subtract(img,temp)
        skel=cv2.bitwise_or(skel,temp)
        img=eroded.copy()
        if cv2.countNonZero(img)==0: break
    return skel

img=cv2.imread(str(IMG)); mask=make_mask(img); sk=skeletonize(mask)
cv2.imwrite(str(MASK),mask)
dbg=img.copy(); dbg[sk>0]=(255,0,0)
cv2.imwrite(str(OUT),dbg)
print('mask pixels',cv2.countNonZero(mask),'skel',cv2.countNonZero(sk))
# endpoints
ys,xs=np.where(sk>0); coords=set(zip(xs,ys))
ends=[]
for x,y in coords:
    deg=sum((x+dx,y+dy) in coords for dx in (-1,0,1) for dy in (-1,0,1) if dx or dy)
    if deg==1: ends.append((x,y))
print('endpoints', len(ends), sorted(ends)[:20])
print('files',OUT,MASK)
