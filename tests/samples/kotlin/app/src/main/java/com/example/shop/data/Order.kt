package com.example.shop.data

import java.time.Instant

data class Order(val id: String, val name: String, val items: List<OrderItem>, val orderedAt: Instant) {
    /** 注文の合計金額を返す。 */
    val totalPrice: Int
        get() = items.sumOf { it.subtotal }

    fun isRecent(now: Instant): Boolean = orderedAt.isAfter(now.minusSeconds(RECENT_SECONDS))

    companion object {
        private const val RECENT_SECONDS = 86_400L

        fun parse(text: String): Order {
            val (id, name) = text.split(",")
            return Order(id, name, emptyList(), Instant.EPOCH)
        }
    }
}

data class OrderItem(val price: Int, val quantity: Int) {
    val subtotal get() = price * quantity
}

fun Int.toPriceText(): String = "%,d円".format(this)
