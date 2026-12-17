import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

final class StudentWorker {

    static int partition(String category, int partitions) {
        return Math.floorMod(category.hashCode(), partitions);
    }

    private static long parseAmount(String text) {
        if (text.isEmpty()) {
            return -1;
        }
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);

            if (c < '0' || c > '9') {
                return -1;
            }
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException e) {
            return -1;
        }
    }

    static void map(Broker.Chunk chunk, int partitions, int level, Broker broker) throws Exception {
        Map<String, Long> sums = new HashMap<>();
        for (String raw : chunk.rows()) {
            String[] fields = raw.split(",", -1);
            if (fields.length != 4) {
                broker.dlq(raw);
                continue;
            }

            String id = fields[0];
            String category = fields[1];
            long amount = parseAmount(fields[2]);
            String status = fields[3];

            boolean paid = status.equals("PAID");

            boolean validStatus = paid
                    || status.equals("PENDING")
                    || status.equals("CANCELLED");

            if (id.isBlank()
                    || category.isBlank()
                    || amount < 0
                    || !validStatus) {

                broker.dlq(raw);
                continue;
            }

            if (!paid) {
                continue;
            }

            if (level == 1) {
                broker.append(
                        partition(category, partitions),
                        id,
                        category,
                        amount
                );
            } else {
                sums.merge(category, amount, Long::sum);
            }
        }

        for (var entry : sums.entrySet()) {

            String category = entry.getKey();
            String key = chunk.id() + ":" + category;

            broker.append(
                    partition(category, partitions),
                    key,
                    category,
                    entry.getValue()
            );
        }
        broker.ack(chunk.tag());
    }

    static void reduce(int partition, int level,
                       Broker broker) throws Exception {

        Map<String, Long> totals = new HashMap<>();
        Set<String> seen = new HashSet<>();

        int next = broker.offset(partition);

        while (true) {
            Broker.Batch batch = broker.read(
                    partition, next, 100
            );
            if (batch.state() == Broker.State.EOF) {
                break;
            }
            if (batch.state() == Broker.State.WAIT) {
                Thread.sleep(5);
                continue;
            }
            for (Broker.Record record : batch.records()) {
                if (level != 4 || seen.add(record.key())) {
                    totals.merge(
                            record.category(),
                            record.value(),
                            Long::sum
                    );
                }
                next = record.offset() + 1;
            }
            broker.commit(partition, next);
        }

        for (var entry : totals.entrySet()) {
            if (entry.getValue() != 0) {
                broker.result(
                        partition,
                        entry.getKey(),
                        entry.getValue()
                );
            }
        }
    }
}