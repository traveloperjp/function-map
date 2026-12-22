package com.example.shop;

import java.util.List;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderApi {
    private final OrderService service;

    public OrderApi(OrderService service) {
        this.service = service;
    }

    @GetMapping
    public List<Order> list() {
        return service.findAll();
    }

    @GetMapping("/{id}")
    public Order show(@PathVariable Long id) {
        return service.find(id);
    }

    @PostMapping(value = "/", consumes = "application/json")
    public Order add(@RequestBody Order order) {
        return service.add(order);
    }
}
