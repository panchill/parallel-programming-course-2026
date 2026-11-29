package lab3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class StudentAggregator implements Aggregator {
    private static final long ANSWER_RESERVE_NANOS = 20_000_000L;

    private final Kit kit;
    private final ExecutorService workers;
    private final Map<String, Semaphore> airlineSlots = new ConcurrentHashMap<>();

    public StudentAggregator(Kit kit) {
        this.kit = kit;
        int poolSize = Math.max(1, kit.intOption("pool", 64));
        this.workers = Executors.newFixedThreadPool(poolSize);
    }

    @Override
    public CompletableFuture<Answer> search(Search s) {
        Set<PriceKey> keys = new LinkedHashSet<>();

        for (Search.Route route : s.routes()) {
            for (Flight flight : route.flights()) {
                keys.add(flight.priceKey());
            }
        }

        Map<PriceKey, CompletableFuture<PriceResult>> calls = new LinkedHashMap<>();

        for (PriceKey key : keys) {
            calls.put(
                    key,
                    CompletableFuture.supplyAsync(() -> fetchPrice(s, key), workers)
            );
        }

        CompletableFuture<?>[] tasks =
                calls.values().toArray(new CompletableFuture<?>[0]);

        return CompletableFuture.allOf(tasks).thenApply(ignored -> {
            Map<PriceKey, PriceResult> responses = new HashMap<>();

            for (Map.Entry<PriceKey, CompletableFuture<PriceResult>> entry
                    : calls.entrySet()) {
                responses.put(entry.getKey(), entry.getValue().join());
            }

            List<Answer.RouteResult> results = new ArrayList<>();
            for (Search.Route route : s.routes()) {
                results.add(routeResult(route, responses));
            }

            return Answer.of(s, results);
        });
    }

    private PriceResult fetchPrice(Search s, PriceKey key) {
        long timeLeft = s.remainingNanos() - ANSWER_RESERVE_NANOS;
        if (timeLeft <= 0) {
            return PriceResult.TIMEOUT;
        }

        Semaphore slots = airlineSlots.computeIfAbsent(
                key.airline(),
                airline -> new Semaphore(kit.limit(airline))
        );

        try {
            if (!slots.tryAcquire(timeLeft, TimeUnit.NANOSECONDS)) {
                return PriceResult.TIMEOUT;
            }

            try {
                while (true) {
                    timeLeft = s.remainingNanos() - ANSWER_RESERVE_NANOS;
                    if (timeLeft <= 0) {
                        return PriceResult.TIMEOUT;
                    }

                    PriceResult response = requestPrice(s, key, timeLeft);
                    if (response.kind() != PriceResult.Kind.ERR) {
                        return response;
                    }
                }
            } finally {
                slots.release();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return PriceResult.TIMEOUT;
        }
    }

    private PriceResult requestPrice(Search s, PriceKey key, long timeLeft)
            throws InterruptedException {
        PriceCall call = kit.client().getAsync(key, s.id());

        try {
            return call.future().get(timeLeft, TimeUnit.NANOSECONDS);
        } catch (TimeoutException e) {
            if (call.cancel()) {
                return PriceResult.TIMEOUT;
            }

            // Читатель уже забрал ответ. Дожидаемся завершения future,
            // чтобы не потерять пришедший OK.
            try {
                return call.future().join();
            } catch (RuntimeException failedResponse) {
                return PriceResult.TIMEOUT;
            }
        } catch (ExecutionException e) {
            call.cancel();
            return PriceResult.TIMEOUT;
        } catch (InterruptedException e) {
            call.cancel();
            throw e;
        }
    }

    private static Answer.RouteResult routeResult(
            Search.Route route,
            Map<PriceKey, PriceResult> responses
    ) {
        int totalPrice = 0;
        boolean incomplete = false;

        for (Flight flight : route.flights()) {
            PriceResult response = responses.get(flight.priceKey());

            if (response == null || !response.ok()) {
                incomplete = true;
                continue;
            }

            int price = response.priceOf(flight.id());
            if (price < 0) {
                return Answer.RouteResult.NO_SEATS;
            }

            totalPrice += price;
        }

        return incomplete
                ? Answer.RouteResult.UNPRICED
                : Answer.RouteResult.priced(totalPrice);
    }

    @Override
    public void close() {
        workers.shutdownNow();
    }
}