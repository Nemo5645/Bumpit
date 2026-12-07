"""Writes OBJ files for the dash pad chevrons (3 nested arrows, outline, green 'used' layer).

DrawActionCell keeps its fixed per-component transforms, so each mesh is authored in the
inverse of its component's transform:
  DashBase  (0,0,1)   scale (.48,.48,.015) -> black outline of all three chevrons
  DashShaft (-3,0,2)  scale (.25,.045,.025) -> green (used) chevrons, always shown on a dash cell
  DashPip i (-17,-12+12i,3) scale (.055,.055,.035) -> blue chevron i, shown while charges > i
Pip 2 is the front chevron, so the front arrow turns green first.
UE imports OBJ as (x, -y, z), so y is negated and face winding reversed on write.
"""
import math, os, sys
OUT = os.path.join(os.path.dirname(__file__), '..', 'ArtSources', 'DashChevron')
CENTRES = [-13.5, 0.0, 13.5]          # chevron k centre on local X (k = pip index, 2 = front)
HALF_SPAN, DEPTH, WIDTH = 20.0, 7.5, 6.0

def chevron(xc, w, extend=0.0, z0=0.0, z1=1.0):
    L = (xc - DEPTH - extend, HALF_SPAN + extend * 1.4); A = (xc + DEPTH + extend * 0.6, 0.0); R = (xc - DEPTH - extend, -HALF_SPAN - extend * 1.4)
    def unit(a, b):
        dx, dy = b[0]-a[0], b[1]-a[1]; l = math.hypot(dx, dy); return dx/l, dy/l
    def norm(d): return (-d[1], d[0])
    d1, d2 = unit(L, A), unit(A, R); n1, n2 = norm(d1), norm(d2); h = w/2
    m = (n1[0]+n2[0], n1[1]+n2[1]); ml = math.hypot(*m); m = (m[0]/ml, m[1]/ml); s = h/(m[0]*n1[0]+m[1]*n1[1])
    Lp = (L[0]+n1[0]*h, L[1]+n1[1]*h); Lm = (L[0]-n1[0]*h, L[1]-n1[1]*h)
    Rp = (R[0]+n2[0]*h, R[1]+n2[1]*h); Rm = (R[0]-n2[0]*h, R[1]-n2[1]*h)
    Ap = (A[0]+m[0]*s, A[1]+m[1]*s); Am = (A[0]-m[0]*s, A[1]-m[1]*s)
    quads = [[Lm, Am, Ap, Lp], [Am, Rm, Rp, Ap]]   # each ccw seen from +z
    faces = []
    for q in quads:
        if (q[1][0]-q[0][0])*(q[2][1]-q[0][1]) - (q[1][1]-q[0][1])*(q[2][0]-q[0][0]) < 0: q = q[::-1]
        top = [(x, y, z1) for x, y in q]; bot = [(x, y, z0) for x, y in q[::-1]]
        faces += [top, bot]
        for i in range(4):
            a, b = q[i], q[(i+1) % 4]
            faces.append([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)])
    return faces

def write(name, faces, pos, scale):
    verts, lines = [], []
    for f in faces:
        idx = []
        for x, y, z in f:
            v = ((x-pos[0])/scale[0], (y-pos[1])/scale[1], (z-pos[2])/scale[2])
            verts.append(v); idx.append(len(verts))
        lines.append('f ' + ' '.join(str(i) for i in reversed(idx)))
    with open(os.path.join(OUT, name + '.obj'), 'w') as fh:
        fh.write(''.join(f'v {x:.5f} {-y:.5f} {z:.5f}\n' for x, y, z in verts) + '\n'.join(lines) + '\n')

os.makedirs(OUT, exist_ok=True)
write('SM_DashOutline', sum((chevron(c, WIDTH + 1.8, 0.9, 0.2, 0.8) for c in CENTRES), []), (0, 0, 1), (.48, .48, .015))
write('SM_DashChevronUsed', sum((chevron(c, WIDTH, 0, 0.2, 1.2) for c in CENTRES), []), (-3, 0, 2), (.25, .045, .025))
for i, c in enumerate(CENTRES):
    write(f'SM_DashChevron{i}', chevron(c, WIDTH, 0, 0.2, 1.6), (-17, -12 + 12*i, 3), (.055, .055, .035))
print('ok')
