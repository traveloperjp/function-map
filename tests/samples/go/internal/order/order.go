package order

import (
	"context"
	"fmt"
	"time"
)

type Order struct {
	Name     string
	PlacedAt time.Time
}

func newOrder(name string) *Order {
	return &Order{Name: name, PlacedAt: time.Now()}
}

func (o *Order) Describe() string {
	return fmt.Sprintf("%s (%s)", o.Name, formatTime(o.PlacedAt))
}

func formatTime(at time.Time) string { return at.Format(time.RFC3339) }

func sortByTime(orders []*Order) []*Order { return orders }

type MemoryStore struct{ orders []*Order }

func NewMemoryStore() *MemoryStore { return &MemoryStore{} }

func (m *MemoryStore) Load(ctx context.Context) ([]*Order, error) { return m.orders, nil }

func (m *MemoryStore) Save(ctx context.Context, order *Order) error {
	m.orders = append(m.orders, order)
	return nil
}
