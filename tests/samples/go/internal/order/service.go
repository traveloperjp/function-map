package order

import "context"

// Store は注文の保存先。
type Store interface {
	Load(ctx context.Context) ([]*Order, error)
	Save(ctx context.Context, order *Order) error
}

type Service struct {
	store Store
}

func NewService(store Store) *Service {
	return &Service{store: store}
}

// List は注文を新しい順に返す。
func (s *Service) List(ctx context.Context) ([]*Order, error) {
	orders, err := s.store.Load(ctx)
	if err != nil {
		return nil, err
	}
	return sortByTime(orders), nil
}

func (s *Service) Place(ctx context.Context, name string) error {
	placed := newOrder(name)
	return s.store.Save(ctx, placed)
}
