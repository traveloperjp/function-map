package com.example.shop

import com.example.shop.data.*
import com.example.shop.ui.OrderViewModel

object AppContainer {
    private val repository: OrderRepository by lazy { RemoteOrderRepository(OrderApi(), buildClock()) }

    fun buildViewModelFactory() = factory { OrderViewModel(repository) }

    private fun buildClock(): Clock = SystemClock()
}
