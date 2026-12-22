package syntax

import (
	"errors"
	"fmt"
	"sync"
)

type Number interface {
	~int | ~float64
}

type (
	Handler func(event Event) error
	Event   struct {
		Name string `json:"name"`
		Body map[string]any
	}
)

const template = `{ "name": "%s" `

type Logger struct{ prefix string }

func (l *Logger) Print(text string) { fmt.Println(l.prefix, text) }

type Bus struct {
	*Logger
	mu       sync.Mutex
	handlers map[string][]Handler
}

func NewBus() *Bus {
	return &Bus{Logger: &Logger{prefix: "bus"}, handlers: map[string][]Handler{}}
}

func (b *Bus) On(name string, handler Handler) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.handlers[name] = append(b.handlers[name], handler)
}

func (b *Bus) Emit(event Event) (err error) {
	defer func() {
		if cause := recover(); cause != nil {
			err = wrap(cause)
		}
	}()
	for _, handler := range b.handlers[event.Name] {
		if err := handler(event); err != nil {
			return errors.Join(err, errBroken)
		}
	}
	b.Print(event.format())
	return nil
}

var errBroken = newError("broken")

func newError(text string) error { return errors.New(text) }

func wrap(cause any) error { return fmt.Errorf("%v", cause) }

func (e Event) format() string { return fmt.Sprintf(template, e.Name) }

func Sum[T Number](numbers ...T) (total T) {
	for _, number := range numbers {
		total += number
	}
	return
}

func Map[T, R any](list []T, change func(T) R) []R {
	changed := make([]R, 0, len(list))
	for index := range list {
		changed = append(changed, change(list[index]))
	}
	return changed
}

func Start(names []string) error {
	bus := NewBus()
	bus.On("start", bus.handleStart)
	bus.On("stop", func(event Event) error { return check(event) })
	lengths := Map(names, countLetters)
	switch total := Sum[int](lengths...); {
	case total > 3:
		go bus.Print("多い")
	default:
		return bus.Emit(Event{Name: "start"})
	}
	return nil
}

func (b *Bus) handleStart(event Event) error { return check(event) }

func check(Event) error { return nil }

func countLetters(text string) int { return len([]rune(text)) }
