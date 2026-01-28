import pygame
from dataclasses import dataclass
from math import sin, cos
import time
import numpy as np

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
    rotation_matrix_x = np.array([
        [1, 0, 0],
        [0, cosx, -sinx],
        [0, sinx, cosx]
    ])
    rotation_matrix_y = np.array([
        [cosy, 0, -siny],
        [0, 1, 0],
        [siny, 0, cosy]
    ])
    rotation_matrix_z = np.array([
        [cosz, -sinz, 0],
        [sinz, cosz, 0],
        [0, 0, 1]
    ])
    rotation_matrix = rotation_matrix_z @ rotation_matrix_y @ rotation_matrix_x
    vertices[:] = vertices @ rotation_matrix.T


def move(vertices, dx, dy, dz):
    for i in range(1, len(vertices)):
        vertices[i] = Vertex(
            vertices[i].x + dx,
            vertices[i].y + dy,
            vertices[i].z + dz,
        )

def project_vertices(vertices, camera_pos, scaling = (1000, 1000)):
    cx, cy, cz = camera_pos
    sx, sy = scaling

    x = vertices[:, 0]
    y = vertices[:, 1]
    z = vertices[:, 2]

    z_diff = cz - z
    z_diff[z_diff == 0] = 0.001

    proj_x = (x - cx) / z_diff * sx + WIDTH/2
    proj_y = (y - cy) / z_diff * sy + HEIGHT/2

    mask = (z - cz) < 0
    projected = np.stack((proj_x, proj_y), axis=1)

    return projected, mask

def draw_wireframe(faces: List[Face], projected_vertices, behind, color, camera_pos: Tuple[float, float, float]):
    for face in faces:
        if behind[face.a] or behind[face.b] or behind[face.c]:
            continue

        tri = [projected_vertices[face.a], projected_vertices[face.b], projected_vertices[face.c]]

        # Backface culling
        if ((tri[1][0] - tri[0][0])*(tri[2][1] - tri[0][1]) - (tri[1][1] - tri[0][1])*(tri[2][0] - tri[0][0])) >= 0:
            continue

        pygame.draw.polygon(screen, color, tri, 3)

def deadzone(v, dz=0.1):
    return 0 if abs(v) < dz else v

# Opens and reads cube.obj

temp_vertices = []
faces = []

with open("./assets/teapot.obj", "r") as cubeFile:
    for line in cubeFile.readlines():
        line = line.strip()
        parameters = line.split(" ")
        if parameters[0] == "v":
            x, y, z = parameters[1:]
            temp_vertices.append([float(x), float(y), float(z)])
        elif parameters[0] == "f":
            a, b, c = parameters[1:]
            if "/" in a:
                a, b, c = a.split("/")[0], b.split("/")[0], c.split("/")[0]
            faces.append(Face(int(a)-1, int(b)-1, int(c)-1))

vertices = np.array(temp_vertices)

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
    projected_vertices, behind = project_vertices(vertices, camera_pos)

    screen.fill(BLACK)
    draw_wireframe(faces, projected_vertices, behind, WHITE, camera_pos)
    pygame.display.flip()
    frame += 1
