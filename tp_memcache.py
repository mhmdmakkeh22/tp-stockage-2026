import time
import random
import json
import memcache


# Memcached client

mc = memcache.Client(['127.0.0.1:11211'], debug=0)


# Metrics

cache_hits = 0
cache_misses = 0
time_f_total = 0.0
time_fc_total = 0.0


# Expensive function (no cache)

def f(x):
    time.sleep(3)  # calcul long simulé
    return x * x * x


# Cached version

def fc(x, ttl=10):
    global cache_hits, cache_misses

    key = f"f:{x}"
    start = time.time()

    cached_value = mc.get(key)
    if cached_value is not None:
        cache_hits += 1
        duration = time.time() - start
        print(f"[CACHE HIT ] f({x}) | {duration:.4f}s")
        return json.loads(cached_value), duration

    cache_misses += 1
    print(f"[CACHE MISS] f({x}) → calcul")
    result = f(x)
    mc.set(key, json.dumps(result), time=ttl)

    duration = time.time() - start
    print(f"[CACHE SET ] f({x}) | {duration:.4f}s")
    return result, duration


# Test loop

def test_loop(N=10):
    global time_f_total, time_fc_total

    print("\n=== DÉBUT DES TESTS ===")

    for i in range(N):
        x = random.randint(0, 5)  # petit intervalle → plus de HITs

        print(f"\nIteration {i+1} | x = {x}")

        # --- f(x) sans cache ---
        start_f = time.time()
        result_f = f(x)
        duration_f = time.time() - start_f
        time_f_total += duration_f
        print(f"[NO CACHE ] f({x}) = {result_f} | {duration_f:.4f}s")

        # --- fc(x) avec cache ---
        result_fc, duration_fc = fc(x)
        time_fc_total += duration_fc


# Main

if __name__ == "__main__":
    test_loop(10)

    print("\n========== RÉSULTATS FINAUX ==========")
    print(f"Cache HITs        : {cache_hits}")
    print(f"Cache MISSes      : {cache_misses}")
    print(f"Temps total f(x)  : {time_f_total:.2f}s")
    print(f"Temps total fc(x) : {time_fc_total:.2f}s")
    print(f"Gain de temps     : {time_f_total - time_fc_total:.2f}s")
