package com.example.shop.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.shop.data.Order
import com.example.shop.data.OrderRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class OrderListState(val orders: List<Order> = emptyList(), val isLoading: Boolean = false)

class OrderViewModel(private val repository: OrderRepository) : ViewModel() {
    private val _state = MutableStateFlow(OrderListState())
    val state = _state.asStateFlow()

    init {
        loadOrders()
    }

    fun loadOrders() {
        viewModelScope.launch {
            _state.value = OrderListState(isLoading = true)
            _state.value = OrderListState(orders = repository.fetchOrders())
        }
    }

    fun cancelOrder(order: Order) = viewModelScope.launch {
        repository.cancelOrder(order.id)
        loadOrders()
    }

    fun findOrder(id: String): Order? = state.value.orders.firstOrNull { it.id == id }
}
