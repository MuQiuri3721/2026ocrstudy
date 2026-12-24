package com.zhiyue.service;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Component
@Profile({"test", "demo"})
public class InMemoryCodeStore implements VerificationCodeStore {

    private record Entry(String value, long expireAtMillis) {
    }

    private static final int SWEEP_THRESHOLD = 512;
    private static final int MAX_ENTRIES = 10_000;
    private final Map<String, Entry> store = new ConcurrentHashMap<>();

    @Override
    public void put(String key, String value, Duration ttl) {
        long now = System.currentTimeMillis();
        if (store.size() >= SWEEP_THRESHOLD) {
            store.entrySet().removeIf(e -> e.getValue().expireAtMillis() < now);
            while (store.size() >= MAX_ENTRIES) {
                var it = store.keySet().iterator();
                if (!it.hasNext()) {
                    break;
                }
                store.remove(it.next());
            }
        }
        store.put(key, new Entry(value, now + ttl.toMillis()));
    }

    @Override
    public String get(String key) {
        Entry entry = store.get(key);
        if (entry == null) {
            return null;
        }
        if (entry.expireAtMillis() < System.currentTimeMillis()) {
            store.remove(key);
            return null;
        }
        return entry.value();
    }

    @Override
    public void delete(String key) {
        store.remove(key);
    }

    @Override
    public long increment(String key, Duration ttl) {
        Entry updated = store.compute(key, (k, current) -> {
            if (current == null || current.expireAtMillis() < System.currentTimeMillis()) {
                return new Entry("1", System.currentTimeMillis() + ttl.toMillis());
            }
            long next = Long.parseLong(current.value()) + 1;
            return new Entry(String.valueOf(next), current.expireAtMillis());
        });
        return Long.parseLong(updated.value());
    }
}
