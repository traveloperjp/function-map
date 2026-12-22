#include <stdlib.h>

struct queue { int *items; int length; };

static void grow_queue(struct queue *q);

struct queue *queue_create(void)
{
	struct queue *q = calloc(1, sizeof(*q));
	if (!q)
		return NULL;
	grow_queue(q);
	return q;
}

static void grow_queue(struct queue *q)
{
	q->items = realloc(q->items, sizeof(int) * (q->length + 16));
}

int
queue_push(struct queue *q, int item)
{
	if (q->length % 16 == 0) {
		grow_queue(q);
	}
	q->items[q->length++] = item;
	return q->length;
}
