package com.example.shop.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.shop.data.Order
import com.example.shop.data.toPriceText

@Composable
fun OrderListScreen(viewModel: OrderViewModel, onOpen: (String) -> Unit, onHelp: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LazyColumn {
        items(state.orders) { order ->
            OrderRow(order, onClick = { onOpen(order.id) })
        }
    }
    if (state.isLoading) Text("読み込み中")
    Button(onClick = viewModel::loadOrders) { Text("更新") }
    Button(onClick = onHelp) { Text("ヘルプ") }
}

@Composable
private fun OrderRow(order: Order, onClick: () -> Unit) {
    Text("${order.name} ${order.totalPrice.toPriceText()}", Modifier.clickable(onClick = onClick))
}

@Composable
fun OrderDetailScreen(viewModel: OrderViewModel, id: String) {
    val order = viewModel.findOrder(id) ?: return
    Text(order.totalPrice.toPriceText())
    Button(onClick = { viewModel.cancelOrder(order) }) { Text("取り消す") }
}

@Composable
fun ShopTheme(content: @Composable () -> Unit) {
    content()
}
