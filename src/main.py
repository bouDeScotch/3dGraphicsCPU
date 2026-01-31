import pygame
from dataclasses import dataclass
from math import sin, cos, sqrt
import time

@dataclass
class Vertex:
    x: float
    y: float
    z: float

@dataclass
class Face:
    a: int
    b: int
    c: int

def rotate(vertices, xRot, yRot, zRot):
    cosx, cosy, cosz = map(cos, [xRot, yRot, zRot])
    sinx, siny, sinz = map(sin, [xRot, yRot, zRot])
    for i in range(1, len(vertices)):
        v = vertices[i]

        # Rotation autour de X
        y = v.y * cosx + v.z * sinx
        z = -v.y * sinx + v.z * cosx
        v = Vertex(v.x, y, z)

        # Rotation autour de Y
        x = v.x * cosy + v.z * siny
        z = -v.x * siny + v.z * cosy
        v = Vertex(x, v.y, z)

        # Rotation autour de Z
        x = v.x * cosz - v.y * sinz
        y = v.x * sinz + v.y * cosz
        vertices[i] = Vertex(x, y, v.z)


def move(vertices, dx, dy, dz):
    for i in range(1, len(vertices)):
        vertices[i] = Vertex(
            vertices[i].x + dx,
            vertices[i].y + dy,
            vertices[i].z + dz,
        )

def screen_pos(real_pos: Vertex, camera_pos, scaling = (1000, 1000)):
    x, y, z = real_pos.x, real_pos.y, real_pos.z
    cx, cy, cz = camera_pos
    sx, sy = scaling
    if z - cz <= 0:
        return None, None
    if z - cz < 0.001:
        z = cz + 0.001
    return (x - cx) / (cz - z) * sx + WIDTH/2, (y - cy) / (cz - z) * sy + HEIGHT/2

def draw_vertices(vertices: List[Vertex], color, camera_pos: Tuple[float, float, float]):
    for vertex in vertices[1:]:
        # Compute on_screen position
        x, y = screen_pos(vertex, camera_pos)
        if x is None:
            continue
        pygame.draw.circle(screen, color, (int(x), int(y)), 5)

def get_color(face: Face, vertices: List[Vertex], color: Tuple[int, int, int], light_dir=(0, 0, -1)):
    A, B, C = vertices[face.a], vertices[face.b], vertices[face.c]

    abx, aby, abz = B.x - A.x, B.y - A.y, B.z - A.z
    acx, acy, acz = C.x - A.x, C.y - A.y, C.z - A.z

    nx = aby * acz - abz * acy
    ny = abz * acx - abx * acz
    nz = abx * acy - aby * acx

    length = sqrt(nx**2 + ny**2 + nz**2)
    if length != 0:
        nx /= length
        ny /= length
        nz /= length

    dot = nx*light_dir[0] + ny*light_dir[1] + nz*light_dir[2]
    intensity = max(0, dot) * 0.9 + 0.1
    return [int(c*intensity) for c in color]

def draw_wireframe(faces: List[Face], projected_vertices: List[Tuple[float, float]], actual_vertices: List[Vertex], color: Tuple[int, int, int], camera_pos: Tuple[float, float, float]):
    i = 0
    sorted_faces = faces.copy()
    sorted_faces.sort(key=lambda elem: max(actual_vertices[v].z for v in [elem.a, elem.b, elem.c]))
    for face in sorted_faces[::-1]:
        # convert to screen pos
        # ax, ay = screen_pos(vertices[face.a], camera_pos)
        # bx, by = screen_pos(vertices[face.b], camera_pos)
        # cx, cy = screen_pos(vertices[face.c], camera_pos)
        ## No need anymore as we precompute the projected positions
        ax, ay = projected_vertices[face.a]
        bx, by = projected_vertices[face.b]
        cx, cy = projected_vertices[face.c]
        if any([ax is None, bx is None, cx is None]):
            continue

        # Backface culling
        if ((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) > 0:
            continue

        tri = [(int(ax), int(ay)), (int(bx), int(by)), (int(cx), int(cy))]
        face_color = get_color(face, actual_vertices, color)
        pygame.draw.polygon(screen, face_color, tri)
        i += 1

def deadzone(v, dz=0.1):
    return 0 if abs(v) < dz else v

# Opens and reads cube.obj

vertices = [-1] # -1 as first value to be directly at index 1 and avoid off-by-one errors
faces = []

with open("./assets/teapot.obj", "r") as cubeFile:
    for line in cubeFile.readlines():
        line = line.strip()
        parameters = line.split(" ")
        if parameters[0] == "v":
            x, y, z = parameters[1:]
            vertices.append(Vertex(float(x), float(y), float(z)))
        elif parameters[0] == "f":
            a, b, c = parameters[1:]
            if "/" in a:
                a, b, c = a.split("/")[0], b.split("/")[0], c.split("/")[0]
            faces.append(Face(int(a), int(b), int(c)))

# rotate(vertices, 0, 0, .3)

dtheta = 1

WIDTH = 1000
HEIGHT = 1000
FPS = 165

WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLACK = (0, 0, 0)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Super CUBE")
clock = pygame.time.Clock()

pygame.joystick.init()
joystick_control = True
if pygame.joystick.get_count() == 0:
    print('No controller connected')
    joystick_control = False
else:
    print(f"{pygame.joystick.get_count()} controller(s) detected")

    joy = pygame.joystick.Joystick(0)
    joy.init()
    print(f"Will use {joy.get_name()}")

camera_pos = (0, 1, -8)
camera_speed = 5

lx, ly, rx, ry = 0, 0, 0, 0

running = True
frame = 0
last_time10 = time.perf_counter()
last_time = last_time10
while running:
    # clock.tick(FPS)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.MOUSEWHEEL:
            camera_pos = (camera_pos[0], camera_pos[1], camera_pos[2]+event.y*0.1)
        if joystick_control:
            lx = deadzone(joy.get_axis(0))
            ly = deadzone(joy.get_axis(1))
            rx = deadzone(joy.get_axis(3))
            ry = deadzone(joy.get_axis(4))
    
    if frame == 10:
        current_time10 = time.perf_counter()
        print(f"FPS : {10/(current_time10 - last_time10):.2f}")
        last_time10 = current_time10
        frame = 0
    current_time = time.perf_counter()
    dt = current_time - last_time
    last_time = current_time
    WIDTH, HEIGHT = screen.get_size()
    if joystick_control:
        camera_pos = (camera_pos[0] - lx*camera_speed*dt, camera_pos[1], camera_pos[2] - ly*camera_speed*dt)
        rotate(vertices, dtheta*ry*dt, dtheta*rx*dt, 0)
    else:
        rotate(vertices, 0, dtheta*dt, 0)
        pass

    # Project every vertices
    projected_vertices = [None] * len(vertices)
    for i in range(1, len(vertices)):
        projected_vertices[i] = screen_pos(vertices[i], camera_pos)

    screen.fill(BLACK)
    draw_wireframe(faces, projected_vertices, vertices, WHITE, camera_pos)
    # draw_vertices(vertices, RED, camera_pos)
    pygame.display.flip()
    frame += 1
