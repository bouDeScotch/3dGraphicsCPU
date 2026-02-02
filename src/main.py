import pygame
from dataclasses import dataclass
from math import sin, cos
import time
import numpy as np
import pygame.gfxdraw
import random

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


def move(vertices, position):
    vertices += position

def get_center(vertices):
    return np.mean(vertices, axis=0)

def project_vertices(vertices, camera_pos, fov_angle = 60):
    cx, cy, cz = camera_pos
    aspect_ratio = WIDTH/HEIGHT

    f = 1/np.tan(np.radians(fov_angle) / 2)

    x = vertices[:, 0]
    y = vertices[:, 1]
    z = vertices[:, 2]

    z_diff = cz - z
    z_diff[z_diff == 0] = 0.001

    proj_x = ((f/aspect_ratio) * (x - cx) / z_diff + 1) * (WIDTH/2)
    proj_y = (f * (y - cy) / z_diff + 1) * (HEIGHT/2)

    mask = (z - cz) < 0
    projected = np.stack((proj_x, proj_y), axis=1)

    return projected, mask

def get_visible_faces(vertices, faces_idxs):
    A = vertices[faces_idxs[:, 0]]
    B = vertices[faces_idxs[:, 1]]
    C = vertices[faces_idxs[:, 2]]

    v1 = B - A
    v2 = C - A
    dets = v1[:, 0] * v2[:, 1] - v1[:, 1] * v2[:, 0]

    return faces_idxs[dets < 0]

def get_face_color(normal, base_color):
    intensity = np.dot(normal, LIGHT_DIR)
    intensity = max(0, intensity)

    intensity = 0.1 + 0.9 * intensity
    return [int(c*intensity) for c in base_color]

def draw_wireframe(faces, projected_vertices, behind, color, camera_pos: Tuple[float, float, float]):
    faces_behind = behind[faces]
    valid_mask = ~np.any(faces_behind, axis=1)
    visible_faces = faces[valid_mask]

    final_faces = get_visible_faces(projected_vertices, visible_faces)
    
    pts_to_draw = np.nan_to_num(projected_vertices)
    pts_to_draw = pts_to_draw.astype(np.int32)

    for face in final_faces:
        pygame.draw.polygon(screen, color, [pts_to_draw[face[0]], pts_to_draw[face[1]], pts_to_draw[face[2]]], 1)

def draw_solid_faces(faces, vertices, projected_vertices, behind, colors):
    faces_behind = behind[faces]
    valid_mask = ~np.any(faces_behind, axis=1)
    visible_faces = faces[valid_mask]

    A_2d = projected_vertices[visible_faces[:, 0]]
    B_2d = projected_vertices[visible_faces[:, 1]]
    C_2d = projected_vertices[visible_faces[:, 2]]
    dets = (B_2d[:, 0] - A_2d[:, 0]) * (C_2d[:, 1] - A_2d[:, 1]) - (B_2d[:, 1] - A_2d[:, 1]) * (C_2d[:, 0] - A_2d[:, 0])
    final_faces = visible_faces[dets < 0]


    tri_points = vertices[final_faces]
    v1 = tri_points[:, 1] - tri_points[:, 0]
    v2 = tri_points[:, 2] - tri_points[:, 0]
    normals = np.cross(v1, v2)

    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    normals /= np.where(norms == 0, 1.0, norms)

    intensities = np.sum(normals * LIGHT_DIR, axis=1)
    intensities = np.clip(intensities, 0, 1)
    intensities = 0.1 + 0.9 * intensities

    z_depth = np.mean(tri_points[:, :, 2], axis=1)

    base_col = np.array(colors)[valid_mask][dets < 0]
    all_colors = intensities[:, np.newaxis] * base_col
    all_colors = all_colors.astype(np.uint8)

    order = np.argsort(z_depth)[::-1]
    sorted_faces = final_faces[order]
    sorted_colors = all_colors[order]    

    pts_int = projected_vertices.astype(np.int32)
    for i in range(len(sorted_faces)):
        pygame.gfxdraw.filled_polygon(screen, pts_int[sorted_faces[i]], sorted_colors[i])

def deadzone(v, dz=0.1):
    return 0 if abs(v) < dz else v

# Opens and reads cube.obj

temp_vertices = []
temp_faces = []

with open("./assets/girl OBJ.obj", "r") as cubeFile:
    for line in cubeFile.readlines():
        line = line.strip()
        parameters = line.split(" ")
        if parameters[0] == "v":
            x, y, z = parameters[1:]
            temp_vertices.append([float(x), float(y), float(z)])
        elif parameters[0] == "f":
            indices = [int(p.split("/")[0]) - 1 for p in parameters[1:]]
            if len(indices) == 3:
                temp_faces.append(indices)
            else:
                for i in range(1, len(indices) - 1):
                    temp_faces.append([indices[0], indices[i], indices[i+1]])

vertices = np.array(temp_vertices)
faces = np.array(temp_faces)
print(f"{len(faces)} triangles")
print(f"{len(vertices)} vertices")
move(vertices, -get_center(vertices))

# Generate random colors
colors = np.array([
    [255, 255, 255] for _ in range(len(faces))
    # [random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)] for _ in range(len(faces))
])

dtheta = 1
fov = 60

WIDTH = 1000
HEIGHT = 1000
FPS = 165

WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLACK = (0, 0, 0)

LIGHT_DIR = np.array([0, 0, -1])

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Super CUBE")

# Load Icon
try:
    icon_surf = pygame.image.load("./assets/icon_simple.bmp")
    pygame.display.set_icon(icon_surf)
except Exception as e:
    print(f"Could not load icon: {e}")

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
            lt = deadzone(joy.get_axis(2))
            rx = deadzone(joy.get_axis(3))
            ry = deadzone(joy.get_axis(4))
            rt = deadzone(joy.get_axis(5))
    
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
        camera_pos = (camera_pos[0] - lx*camera_speed*dt, camera_pos[1] - ((lt * 2)-1)*camera_speed*dt + ((rt * 2) - 1)*camera_speed*dt, camera_pos[2] - ly*camera_speed*dt)
        rotate(vertices, dtheta*ry*dt, dtheta*rx*dt, 0)
    else:
        rotate(vertices, 0, dtheta*dt, 0)

    # Project every vertices
    projected_vertices, behind = project_vertices(vertices, camera_pos, fov)

    screen.fill(BLACK)
    # draw_wireframe(faces, projected_vertices, behind, WHITE, camera_pos)
    draw_solid_faces(faces, vertices, projected_vertices, behind, colors)
    pygame.display.flip()
    frame += 1
