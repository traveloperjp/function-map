package com.example.shop;

import com.example.shop.order.Order;
import com.example.shop.order.OrderService;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderResponse getOrder(String id) {
        return OrderResponse.from(service.findOrder(id));
    }

    @PostMapping
    public List<OrderResponse> createOrder(OrderDraft draft) {
        Order order = service.placeOrder(draft.name());
        log("作成: " + order.describe());
        return service.findOrders().stream().map(OrderResponse::from).toList();
    }

    private void log(String text) {
        System.out.println(text);
    }

    record OrderDraft(String name) {}

    record OrderResponse(String id, String text) {
        static OrderResponse from(Order order) {
            return new OrderResponse(order.getId(), order.describe());
        }
    }
}
