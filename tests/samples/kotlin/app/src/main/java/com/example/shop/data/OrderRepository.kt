package com.example.shop.data

import java.time.Instant

interface Clock {
    fun now(): Instant
}

class SystemClock : Clock {
    override fun now(): Instant = Instant.now()
}

interface OrderRepository {
    suspend fun fetchOrders(): List<Order>
    suspend fun cancelOrder(id: String)
}

class RemoteOrderRepository(
    private val api: OrderApi,
    private val clock: Clock,
) : OrderRepository {
    private val cache = mutableMapOf<String, Order>()

    override suspend fun fetchOrders(): List<Order> {
        val orders = api.requestOrders().map { line -> Order.parse(line) }
        orders.filter { it.isRecent(clock.now()) }.forEach(::remember)
        return orders
    }

    override suspend fun cancelOrder(id: String) {
        api.deleteOrder(id)
        cache.remove(id)
    }

    private fun remember(order: Order) {
        cache[order.id] = order
    }
}

class OrderApi {
    suspend fun requestOrders(): List<String> = listOf("1,本")

    suspend fun deleteOrder(id: String) = Unit
}
