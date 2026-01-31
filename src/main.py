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

def apply_view_transform(vertices, camera_pos, yaw, pitch):
    # 1. Translation: Move world so camera is at (0,0,0)
    rel_vertices = vertices - camera_pos

    # 2. Rotation: Rotate world opposite to camera rotation
    # We want to align the camera's view direction with the Z axis (or -Z)
    
    # Yaw Rotation (around Y)
    # If camera rotates +Yaw (right), world rotates -Yaw (left)
    cy, sy = np.cos(yaw), np.sin(yaw)
    
    # Rotation matrix for -Yaw around Y
    # cos(-a) = cos(a), sin(-a) = -sin(a)
    # Standard Ry(theta) = [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    # Ry(-yaw) = [[c, 0, -s], [0, 1, 0], [s, 0, c]]
    rot_y = np.array([
        [cy, 0, -sy],
        [0, 1, 0],
        [sy, 0, cy]
    ])
    
    # Pitch Rotation (around X)
    # If camera looks up (+Pitch), world rotates down (-Pitch)
    cx, sx = np.cos(pitch), np.sin(pitch)
    # Rx(-pitch)
    rot_x = np.array([
        [1, 0, 0],
        [0, cx, sx],
        [0, -sx, cx]
    ])
    
    # Apply Y then X (standard FPS order inverse)
    return rel_vertices @ rot_y @ rot_x

def move(vertices, position):
    vertices += position

def get_center(vertices):
    return np.mean(vertices, axis=0)

def project_vertices(view_vertices, fov_angle=60):
    aspect_ratio = WIDTH/HEIGHT
    f = 1/np.tan(np.radians(fov_angle) / 2)

    x = view_vertices[:, 0]
    y = view_vertices[:, 1]
    z = view_vertices[:, 2]

    # Z is positive in front of camera (View Space)
    # We clip anything behind camera (z <= near_clip)
    
    z_safe = np.copy(z)
    z_safe[z_safe < 0.1] = 0.1

    # Standard Projection
    # x' = x * f / z
    # y' = y * f / z
    
    # NOTE: Screen Y goes DOWN, 3D Y goes UP. We invert Y.
    # We add WIDTH/2, HEIGHT/2 to center on screen.
    
    proj_x = ((f/aspect_ratio) * x / z_safe) * (WIDTH/2) + (WIDTH/2)
    proj_y = (-(f * y) / z_safe) * (HEIGHT/2) + (HEIGHT/2) 

    # Clip very close or behind
    mask = z < 0.1
    
    projected = np.stack((proj_x, proj_y), axis=1)

    return projected, mask

def get_visible_faces(vertices, faces_idxs):
    A = vertices[faces_idxs[:, 0]]
    B = vertices[faces_idxs[:, 1]]
    C = vertices[faces_idxs[:, 2]]

    v1 = B - A
    v2 = C - A
    dets = v1[:, 0] * v2[:, 1] - v1[:, 1] * v2[:, 0]

    return faces_idxs[dets > 0]

def draw_solid_faces(faces, vertices, projected_vertices, behind, colors, view_vertices):
    # Cull triangles if ANY vertex is behind the camera / too close
    # This prevents the "infinite triangle" glitch (white screen flash)
    faces_behind = behind[faces]
    
    # If ANY vertex of the face is masked (behind), discard the whole face
    valid_mask = ~np.any(faces_behind, axis=1)
    visible_faces = faces[valid_mask]

    if len(visible_faces) == 0:
        return

    # Backface culling
    A_2d = projected_vertices[visible_faces[:, 0]]
    B_2d = projected_vertices[visible_faces[:, 1]]
    C_2d = projected_vertices[visible_faces[:, 2]]
    
    # Cross product 2D
    dets = (B_2d[:, 0] - A_2d[:, 0]) * (C_2d[:, 1] - A_2d[:, 1]) - (B_2d[:, 1] - A_2d[:, 1]) * (C_2d[:, 0] - A_2d[:, 0])
    
    # Only draw faces facing the camera
    final_faces = visible_faces[dets < 0]

    if len(final_faces) == 0:
        return

    tri_points = view_vertices[final_faces]
    
    v1 = tri_points[:, 1] - tri_points[:, 0]
    v2 = tri_points[:, 2] - tri_points[:, 0]
    normals = np.cross(v1, v2)

    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    normals /= np.where(norms == 0, 1.0, norms)

    # Lighting: Fixed direction in View Space
    view_light_dir = np.array([-0.5, 1.0, -0.5]) # Light from top-left-back
    view_light_dir /= np.linalg.norm(view_light_dir)
    
    # Calculate intensity based on normal
    intensities = np.sum(normals * view_light_dir, axis=1)
    intensities = np.clip(intensities, 0, 1) # Only lit if facing light
    intensities = 0.2 + 0.8 * intensities # Ambient light floor

    # Z-Sorting (Painter's Algorithm)
    # We must draw from FARTHEST to NEAREST.
    # In our system (Z+ is forward), Far = Large Z, Near = Small Z.
    # We want Large Z -> Small Z.
    z_depth = np.mean(tri_points[:, :, 2], axis=1)

    base_col = np.array(colors)[valid_mask][dets < 0]
    all_colors = intensities[:, np.newaxis] * base_col
    all_colors = all_colors.astype(np.uint8)

    # argsort gives [Smallest Z ... Largest Z] -> [Near ... Far]
    # We reverse it [::-1] to get [Far ... Near]
    order = np.argsort(z_depth)[::-1]
    
    sorted_faces = final_faces[order]
    sorted_colors = all_colors[order]    

    pts_int = projected_vertices.astype(np.int32)
    for i in range(len(sorted_faces)):
        pygame.gfxdraw.filled_polygon(screen, pts_int[sorted_faces[i]], sorted_colors[i])

def deadzone(v, dz=0.1):
    return 0 if abs(v) < dz else v

# --- MAIN ---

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

colors = np.array([
    [255, 255, 255] for _ in range(len(faces))
])

dtheta = 1
fov = 60

WIDTH = 1000
HEIGHT = 1000
FPS = 165

WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLACK = (0, 0, 0)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Super CUBE - Free Cam (ZQSD/WASD + Mouse)")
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

# Camera State
camera_pos = np.array([0.0, 1.0, -8.0])
camera_yaw = 0.0
camera_pitch = 0.0

camera_speed = 5
rot_speed_joy = 2.0
mouse_sensitivity = 0.002 # Lowered sensitivity

lx, ly, rx, ry = 0, 0, 0, 0

# Mouse Setup
pygame.mouse.set_visible(False)
pygame.event.set_grab(True)
mouse_locked = True

running = True
frame = 0
last_time10 = time.perf_counter()
last_time = last_time10

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                mouse_locked = not mouse_locked
                pygame.mouse.set_visible(not mouse_locked)
                pygame.event.set_grab(mouse_locked)
        elif event.type == pygame.MOUSEBUTTONDOWN and not mouse_locked:
             mouse_locked = True
             pygame.mouse.set_visible(False)
             pygame.event.set_grab(True)

    current_time = time.perf_counter()
    dt = current_time - last_time
    last_time = current_time
    
    if frame == 10:
        current_time10 = time.perf_counter()
        print(f"FPS : {10/(current_time10 - last_time10):.2f}")
        last_time10 = current_time10
        frame = 0
    
    WIDTH, HEIGHT = screen.get_size()

    # Input Handling
    lx, ly = 0, 0
    rx, ry = 0, 0
    vertical = 0
    
    keys = pygame.key.get_pressed()
    # Support BOTH ZQSD (Azerty) and WASD (Qwerty)
    if keys[pygame.K_z] or keys[pygame.K_w] or keys[pygame.K_UP]:    ly += 1 
    if keys[pygame.K_s] or keys[pygame.K_DOWN]:                      ly -= 1 
    if keys[pygame.K_q] or keys[pygame.K_a] or keys[pygame.K_LEFT]:  lx -= 1 
    if keys[pygame.K_d] or keys[pygame.K_RIGHT]:                     lx += 1 
    if keys[pygame.K_SPACE]:  vertical += 1
    if keys[pygame.K_LSHIFT]: vertical -= 1
    
    if mouse_locked:
        mouse_dx, mouse_dy = pygame.mouse.get_rel()
        camera_yaw += mouse_dx * mouse_sensitivity
        camera_pitch += mouse_dy * mouse_sensitivity
    
    if joystick_control:
        lx += deadzone(joy.get_axis(0))
        ly -= deadzone(joy.get_axis(1)) 
        camera_yaw += deadzone(joy.get_axis(2)) * rot_speed_joy * dt
        camera_pitch += deadzone(joy.get_axis(3)) * rot_speed_joy * dt
        lt = (joy.get_axis(4) + 1) / 2
        rt = (joy.get_axis(5) + 1) / 2
        vertical += (rt - lt)

    # Update Camera
    move_speed = camera_speed * dt
    
    # Direction vectors
    fwd_x = np.sin(camera_yaw)
    fwd_z = np.cos(camera_yaw)
    right_x = np.cos(camera_yaw)
    right_z = -np.sin(camera_yaw)
    
    camera_pos[0] += (lx * right_x + ly * fwd_x) * move_speed
    camera_pos[2] += (lx * right_z + ly * fwd_z) * move_speed
    camera_pos[1] += vertical * move_speed

    # Render
    view_vertices = apply_view_transform(vertices, camera_pos, camera_yaw, camera_pitch)
    projected_vertices, behind = project_vertices(view_vertices, fov)

    screen.fill(BLACK)
    draw_solid_faces(faces, vertices, projected_vertices, behind, colors, view_vertices)
    
    pygame.display.flip()
    frame += 1
