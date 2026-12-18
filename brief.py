"""Persistent shared intent, kept separate from iteration history."""
import hashlib
from pathlib import Path
from core import Store, RunLock

DEFAULTS = {
    'chair': 'A simple freestanding wooden chair with four legs, a rectangular seat, an upright slatted backrest, and warm oak material. Match the reference silhouette and proportions. It should read as a coherent, usable piece of furniture from additional views.',
    'gada': 'An ornate ceremonial Indian gada (mace), displayed upright. A broad, squat hammered dark-iron head is framed by substantial antique-gold meridian ribs and horizontal bands, floral relief, red ruby medallions, and small green gemstones near the crown. A gold finial tops the head; lotus-like gold collars connect it to a long, relatively slender iron grip with gold rings, a leather wrist loop, and a decorated lotus pommel. Match the supplied reference proportions, material contrast, and ornament scale. This is a decorative fantasy asset; unseen surfaces should remain coherent with the visible design.',
}

def validate_description(text):
    if not isinstance(text,str) or not text.strip():
        raise ValueError('Project description must contain text')
    text=text.strip()
    if len(text)>20000:
        raise ValueError('Project description must be at most 20,000 characters')
    return text

def description_for(config,store):
    path=store.root/'description.txt'
    if path.is_file():
        return validate_description(path.read_text(encoding='utf-8-sig'))
    return validate_description(config.get('description',DEFAULTS.get(config.get('asset','chair'),DEFAULTS['chair'])))

def save_description(store,text):
    text=validate_description(text)
    path=store.root/'description.txt'
    temp=path.with_suffix('.txt.tmp')
    temp.write_text(text+'\n',encoding='utf-8')
    temp.replace(path)
    store.event('description_updated',sha256=hashlib.sha256(text.encode()).hexdigest())
    return text

def set_description(root,text):
    store=Store(root)
    with RunLock(store.root):
        store.load()  # Require an existing run; geometry and revision pointer stay untouched.
        save_description(store,text)
    print('Updated shared description; saved scene and revisions are unchanged.')
