package main

import (
	"log"
	"net/http"

	"example.com/shop/internal/order"
)

func main() {
	store := order.NewMemoryStore()
	service := order.NewService(store)
	mux := http.NewServeMux()
	mux.HandleFunc("GET /orders", listOrders(service))
	log.Fatal(http.ListenAndServe(":8080", withLog(mux)))
}

func listOrders(service *order.Service) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		orders, err := service.List(r.Context())
		if err != nil {
			writeError(w, err)
			return
		}
		for _, item := range orders {
			_, _ = w.Write([]byte(item.Describe()))
		}
	}
}

func withLog(next http.Handler) http.Handler {
	return next
}

func writeError(w http.ResponseWriter, err error) {
	http.Error(w, err.Error(), http.StatusInternalServerError)
}
