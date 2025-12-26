from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from perlin_noise import PerlinNoise
import random

app = Ursina()

# --- Performance & Optimization ---
window.exit_button.visible = False
window.vsync = False
window.fps_counter.enabled = True
scene.fog_density = 0.04
Sky(texture='assets/sky.png')

# --- Assets ---
def get_tex(name):
    t = load_texture(f'assets/{name}.png')
    if t: t.filtering = None
    return t or 'white_cube'

textures = {
    'grass': get_tex('grass'), 'dirt': get_tex('dirt'), 'stone': get_tex('stone'),
    'sand': get_tex('sand'), 'water': get_tex('water'), 'wood': get_tex('wood'),
    'leaves': get_tex('leaves'), 'zombie': get_tex('zombie'), 
    'sword': get_tex('sword'), 'apple': get_tex('apple')
}

# --- Stats & Inventory ---
inventory = [
    {'name': 'sword', 'count': 1}, {'name': 'apple', 'count': 10},
    {'name': 'grass', 'count': 64}, {'name': 'dirt', 'count': 64},
    {'name': 'stone', 'count': 0}, {'name': 'wood', 'count': 0}
]
selected_slot = 0
health = 100

# --- Player & UI ---
player = FirstPersonController(y=20, speed=8)
player.cursor.visible = False

hand = Entity(parent=camera.ui, model='quad', scale=(0.3, 0.3), position=(0.6, -0.3), texture=textures['sword'])
hp_bar = Text(text='', position=(-0.8, -0.45), color=color.red, scale=2.5)

hotbar = Entity(parent=camera.ui, model='quad', scale=(0.7, 0.08), position=(0, -0.45), color=color.black66)
item_texts = []
for i in range(9):
    slot = Entity(parent=hotbar, model='quad', scale=(0.1, 0.8), x=-0.44 + (i * 0.11), color=color.white33)
    t = Text(parent=slot, text='', scale=7, origin=(0,0), y=0.1)
    item_texts.append(t)

def update_ui():
    for i in range(9):
        if i < len(inventory):
            item = inventory[i]
            item_texts[i].text = f"{item['name'][:2].upper()}\n{item['count']}"
            item_texts[i].parent.color = color.yellow if i == selected_slot else color.white33
        else:
            item_texts[i].text = ""
    if inventory[selected_slot]['name'] in textures:
        hand.texture = textures[inventory[selected_slot]['name']]

# --- Animations & Effects ---
def weapon_animation():
    hand.animate_position((0.7, -0.4, 0), duration=0.1)
    invoke(hand.animate_position, (0.6, -0.3, 0), duration=0.1, delay=0.12)

def damage_tilt():
    camera.shake(duration=0.2)
    camera.animate_rotation_z(3, duration=0.1)
    invoke(setattr, camera, 'rotation_z', 0, delay=0.2)

# --- Mobs ---
zombies = []
class Zombie(Entity):
    def __init__(self, position=(0,0,0)):
        super().__init__(model='cube', texture=textures['zombie'], scale=(1,2,1), position=position, collider='box', origin_y=-0.5)
        self.hp = 5
        self.cooldown = 0
    def update(self):
        dist = distance(self.position, player.position)
        if 1.5 < dist < 15:
            self.look_at(player.position)
            self.position += self.forward * time.dt * 3
        if dist <= 1.5:
            self.cooldown -= time.dt
            if self.cooldown <= 0:
                global health; health -= 10
                damage_tilt(); self.cooldown = 2

# --- Infinite World Engine ---
world_blocks = {}
noise = PerlinNoise(octaves=2, seed=2025)

class Voxel(Entity):
    def __init__(self, position=(0,0,0), b_type='grass'):
        super().__init__(position=position, model='cube', texture=textures.get(b_type), collider='box' if b_type != 'water' else None)
        self.block_type = b_type
        if b_type == 'water': self.alpha = 0.6

def spawn_tree(x, y, z):
    h = random.randint(4, 5)
    for i in range(1, h): Voxel((x, y+i, z), 'wood')
    for lx in range(-2, 3):
        for ly in range(0, 3):
            for lz in range(-2, 3):
                if random.random() > 0.4 and abs(lx)+abs(ly)+abs(lz) < 4:
                    Voxel((x+lx, y+h+ly, z+lz), 'leaves')

def input(key):
    global selected_slot, health
    if key in '123456789':
        idx = int(key) - 1
        if idx < len(inventory):
            selected_slot = idx; update_ui()
    
    if key == 'left mouse down':
        weapon_animation()
        if mouse.hovered_entity:
            t = mouse.hovered_entity
            if isinstance(t, Zombie):
                t.hp -= 1; t.blink(color.red)
                if t.hp <= 0: destroy(t)
            elif isinstance(t, Voxel) and t.block_type != 'water':
                for s in inventory:
                    if s['name'] == t.block_type: s['count'] += 1; break
                # Smart mining: 50 blocks depth hidden
                Voxel(t.position + (0,-1,0), 'stone')
                destroy(t); update_ui()

    if key == 'right mouse down' and mouse.hovered_entity:
        item = inventory[selected_slot]
        if item['name'] == 'apple' and item['count'] > 0:
            health = min(100, health + 20) # Apple Heals!
            item['count'] -= 1; update_ui()
        elif item['count'] > 0 and item['name'] != 'sword':
            Voxel(mouse.hovered_entity.position + mouse.normal, item['name'])
            item['count'] -= 1; update_ui()

# --- Infinite Generation Logic ---
generated_chunks = set()
def update():
    global health
    hp_bar.text = f'HP: {"♥" * (int(health)//10)}'
    
    px, pz = floor(player.x), floor(player.z)
    vd = 6 # Render distance for FPS
    for z in range(pz-vd, pz+vd):
        for x in range(px-vd, px+vd):
            if (x, z) not in generated_chunks:
                h = floor(noise([x/24, z/24]) * 6)
                if h < -2:
                    Voxel((x, -2, z), 'water')
                    Voxel((x, -3, z), 'sand') # Water bed
                else:
                    Voxel((x, h, z), 'grass')
                    Voxel((x, h-1, z), 'dirt')
                    Voxel((x, h-2, z), 'stone') # Core stone
                    if random.random() > 0.99: spawn_tree(x, h, z)
                    if random.random() > 0.997: zombies.append(Zombie((x, h+2, z)))
                generated_chunks.add((x, z))
    
    if health <= 0 or player.y < -50: player.position, health = (0, 20, 0), 100

update_ui()
app.run()
