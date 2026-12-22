package com.example.shop.order;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public class OrderService {
    private final OrderRepository repository;
    private final List<OrderListener> listeners = new ArrayList<>();

    public OrderService(OrderRepository repository) {
        this.repository = repository;
        listeners.add(new OrderListener() {
            @Override
            public void onPlaced(Order order) {
                countOrder();
            }
        });
    }

    public Order placeOrder(String name) {
        var order = new Order(UUID.randomUUID().toString(), name);
        repository.save(order);
        for (OrderListener listener : listeners) {
            listener.onPlaced(order);
        }
        return order;
    }

    public Order findOrder(String id) {
        return repository.findById(id).orElseThrow(() -> new OrderNotFoundException(id));
    }

    public List<Order> findOrders() {
        return repository.findAll();
    }

    private void countOrder() {}
}

interface OrderListener {
    void onPlaced(Order order);
}

class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String id) {
        super("注文がありません: " + id);
    }
}
