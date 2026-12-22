package com.example.shop;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderStore store;

    OrderService(OrderStore store) { this.store = store; }

    List<Order> findAll() { return store.findAll(); }

    Order find(Long id) { return store.findById(id).orElseThrow(this::createError); }

    Order add(Order order) { return store.save(order); }

    private RuntimeException createError() { return new RuntimeException("なし"); }
}

interface OrderStore extends JpaRepository<Order, Long> {
}

record Order(Long id, int price) {}
