package com.example.shop.order;

public class Order extends Entity {
    private final String name;

    public Order(String id, String name) {
        super(id);
        this.name = name;
    }

    public String describe() {
        return "%s: %s".formatted(getId(), name);
    }
}

abstract class Entity {
    private final String id;

    protected Entity(String id) {
        this.id = id;
    }

    public String getId() {
        return id;
    }
}
