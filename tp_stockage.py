import os
import io
import time
import uuid
from dataclasses import dataclass
from typing import Optional, List, Dict

from PIL import Image

# Memcached
from pymemcache.client.base import Client



# Utils: timing + image display

def now() -> float:
    return time.perf_counter()

def show_image_from_bytes(b: bytes, title: str = ""):
    img = Image.open(io.BytesIO(b))
    if title:
        try:
            img.info["title"] = title
        except Exception:
            pass
    img.show()

def read_file_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()

def write_file_bytes(path: str, b: bytes):
    with open(path, "wb") as f:
        f.write(b)



# Part 1: File System class (FS)

class FS:
    def __init__(self, root_dir: str):
        self.root_dir = root_dir

    def create_dir(self):
        os.makedirs(self.root_dir, exist_ok=True)

    def list(self) -> List[str]:
        if not os.path.exists(self.root_dir):
            return []
        return sorted(os.listdir(self.root_dir))

    def write(self, filename: str, data: bytes) -> str:
        self.create_dir()
        path = os.path.join(self.root_dir, filename)
        write_file_bytes(path, data)
        return path

    def read(self, filename: str) -> bytes:
        path = os.path.join(self.root_dir, filename)
        return read_file_bytes(path)

    def delete(self, filename: str):
        path = os.path.join(self.root_dir, filename)
        if os.path.exists(path):
            os.remove(path)



# Part 2: RAM storage (simple)

class RAMStore:
    def __init__(self):
        self.data: Dict[str, bytes] = {}

    def create(self, key: str, value: bytes):
        self.data[key] = value

    def read(self, key: str) -> Optional[bytes]:
        return self.data.get(key)

    def delete(self, key: str):
        self.data.pop(key, None)



# Part 4: LRU (doubly linked list)

@dataclass
class _Node:
    key: str
    prev: Optional["_Node"] = None
    next: Optional["_Node"] = None

class LRU:
  
    def __init__(self, capacity_n: int, evict_m: int):
        if capacity_n <= 0:
            raise ValueError("capacity_n must be > 0")
        if evict_m <= 0:
            raise ValueError("evict_m must be > 0")
        self.N = capacity_n
        self.M = evict_m

        self.head: Optional[_Node] = None
        self.tail: Optional[_Node] = None
        self.nodes: Dict[str, _Node] = {}
        self.size = 0

    def _remove_node(self, node: _Node):
        if node.prev:
            node.prev.next = node.next
        else:
            self.head = node.next

        if node.next:
            node.next.prev = node.prev
        else:
            self.tail = node.prev

        node.prev = None
        node.next = None

    def _add_to_head(self, node: _Node):
        node.prev = None
        node.next = self.head
        if self.head:
            self.head.prev = node
        self.head = node
        if self.tail is None:
            self.tail = node

    def _move_to_head(self, node: _Node):
        if node is self.head:
            return
        self._remove_node(node)
        self._add_to_head(node)

    def create(self, key: str) -> List[str]:
        evicted = []
        if key in self.nodes:
            self._move_to_head(self.nodes[key])
        else:
            node = _Node(key=key)
            self.nodes[key] = node
            self._add_to_head(node)
            self.size += 1

        # if overflow, evict M last keys
        if self.size > self.N:
            for _ in range(min(self.M, self.size)):
                if self.tail is None:
                    break
                k = self.tail.key
                self.delete(k)
                evicted.append(k)

        return evicted

    def read(self, key: str):
        if key in self.nodes:
            self._move_to_head(self.nodes[key])

    def delete(self, key: str):
        node = self.nodes.get(key)
        if not node:
            return
        self._remove_node(node)
        self.nodes.pop(key, None)
        self.size -= 1

    def keys_mru_to_lru(self) -> List[str]:
        out = []
        cur = self.head
        while cur:
            out.append(cur.key)
            cur = cur.next
        return out



# Part 3 + 4: Memcached wrapper + LRU integration

class Mem:
    def __init__(self, host="127.0.0.1", port=11211, lru: Optional[LRU] = None):
        self.client = Client((host, port), connect_timeout=1, timeout=1)
        self.lru = lru

    def create(self, key: str, value: bytes, expire_s: int = 0) -> List[str]:
        """
        Returns list of keys evicted by LRU (to delete from memcached).
        """
        evicted = []
        if self.lru:
            evicted = self.lru.create(key)
        # store
        self.client.set(key, value, expire=expire_s)

        # If LRU evicted keys, delete them from memcached too
        for k in evicted:
            self.client.delete(k)

        return evicted

    def read(self, key: str) -> Optional[bytes]:
        val = self.client.get(key)
        if val is not None and self.lru:
            self.lru.read(key)
        return val

    def delete(self, key: str):
        if self.lru:
            self.lru.delete(key)
        self.client.delete(key)



# Benchmarks (write/read timings)

def bench_fs(fs: FS, data: bytes, display: bool = True):
    print("\n=== TEST FS (système de fichiers) ===")
    fs.create_dir()

    # Write
    filename = f"out_{uuid.uuid4().hex}.bin"
    t0 = now()
    out_path = fs.write(filename, data)
    t1 = now()
    print(f"[FS] Write time: {(t1 - t0)*1000:.2f} ms -> {out_path}")

    # Read (ATTENTION: OS page cache -> l'énoncé conseille fichier différent)
    t2 = now()
    data2 = fs.read(filename)
    t3 = now()
    print(f"[FS] Read time: {(t3 - t2)*1000:.2f} ms")

    if display:
        show_image_from_bytes(data2, "FS read-back")

    # cleanup
    # fs.delete(filename)

def bench_ram(ram: RAMStore, data: bytes, display: bool = True):
    print("\n=== TEST RAM ===")
    key = f"img:{uuid.uuid4().hex}"

    t0 = now()
    ram.create(key, data)
    t1 = now()
    print(f"[RAM] Write time: {(t1 - t0)*1000:.4f} ms")

    t2 = now()
    data2 = ram.read(key)
    t3 = now()
    print(f"[RAM] Read time: {(t3 - t2)*1000:.4f} ms")

    if data2 is None:
        print("[RAM] ERROR: missing key")
        return

    if display:
        show_image_from_bytes(data2, "RAM read-back")

def bench_memcached(mem: Mem, data: bytes, display: bool = True, expire_s: int = 0):
    print("\n=== TEST MEMCACHED ===")
    key = f"img:{uuid.uuid4().hex}"

    t0 = now()
    evicted = mem.create(key, data, expire_s=expire_s)
    t1 = now()
    print(f"[MEM] Write time: {(t1 - t0)*1000:.2f} ms (evicted={evicted})")

    t2 = now()
    data2 = mem.read(key)
    t3 = now()
    print(f"[MEM] Read time: {(t3 - t2)*1000:.2f} ms")

    if data2 is None:
        print("[MEM] MISS (clé absente ou expirée)")
        return

    if display:
        show_image_from_bytes(data2, "Memcached read-back")


def demo_lru(mem: Mem, n: int, m: int):
    """
    Small demo to show eviction behavior.
    """
    print("\n=== DEMO LRU ===")
    print(f"LRU capacity N={n}, evict M={m}")
    print("On ajoute N+3 clés -> doit évincer par paquets de M quand dépasse N")

    for i in range(n + 3):
        k = f"k{i}"
        mem.create(k, f"value{i}".encode("utf-8"))
        if mem.lru:
            print(f"After create({k}) -> LRU: {mem.lru.keys_mru_to_lru()}")

    # Access some keys to update recency
    if mem.lru:
        print("\nOn lit k2 puis k1 (elles deviennent MRU)")
        mem.read("k2")
        mem.read("k1")
        print("LRU:", mem.lru.keys_mru_to_lru())


# MAIN

def main():
    # 1) CHANGE THIS to your image path
    IMAGE_PATH = "redEyes.jpeg"

    if not os.path.exists(IMAGE_PATH):
        print("ERROR: Please set IMAGE_PATH to a real image file path.")
        print("Example: IMAGE_PATH = r'C:\\Users\\...\\image.jpg' on Windows")
        return

    # Load input image bytes
    data = read_file_bytes(IMAGE_PATH)
    print(f"Loaded image: {IMAGE_PATH} ({len(data)} bytes)")
    show_image_from_bytes(data, "Original")

    # FS test
    fs = FS(root_dir="tp_storage_dir")
    bench_fs(fs, data, display=True)

    # RAM test
    ram = RAMStore()
    bench_ram(ram, data, display=True)

    # Memcached test (no LRU)
    try:
        mem = Mem(host="127.0.0.1", port=11211, lru=None)
        bench_memcached(mem, data, display=True, expire_s=0)

        # Expiration test (optional)
        print("\n=== TEST EXPIRATION (expire=2s) ===")
        key = f"exp:{uuid.uuid4().hex}"
        mem.create(key, b"hello", expire_s=2)
        print("Immediately read:", mem.read(key))
        time.sleep(3)
        print("After 3s read:", mem.read(key), "(should be None)")

    except Exception as e:
        print("\n[MEMCACHED] ERROR: cannot connect to memcached.")
        print("Make sure memcached is running on 127.0.0.1:11211")
        print("Details:", e)

    # Memcached + LRU integrated
    try:
        lru = LRU(capacity_n=5, evict_m=2)
        mem_lru = Mem(host="127.0.0.1", port=11211, lru=lru)

        print("\n=== TEST MEMCACHED + LRU (image) ===")
        bench_memcached(mem_lru, data, display=False, expire_s=0)
        print("LRU state:", lru.keys_mru_to_lru())

        # Show eviction behavior on small keys
        demo_lru(mem_lru, n=5, m=2)

    except Exception as e:
        print("\n[MEMCACHED+LRU] ERROR:", e)

    print("\nDone.")

if __name__ == "__main__":
    main()
