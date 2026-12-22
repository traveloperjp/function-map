package com.example.shop

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.shop.ui.OrderDetailScreen
import com.example.shop.ui.OrderListScreen
import com.example.shop.ui.OrderViewModel
import com.example.shop.ui.ShopTheme

class MainActivity : ComponentActivity() {
    private val viewModel: OrderViewModel by viewModels { AppContainer.buildViewModelFactory() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            ShopTheme { ShopApp(viewModel) { openHelp() } }
        }
    }

    private fun openHelp() {
        startActivity(Intent(this, HelpActivity::class.java))
    }
}

class HelpActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
    }
}

@Composable
fun ShopApp(viewModel: OrderViewModel, onHelp: () -> Unit) {
    val navController = rememberNavController()
    NavHost(navController, startDestination = "orders") {
        composable("orders") {
            OrderListScreen(
                viewModel = viewModel,
                onOpen = { id -> navController.navigate("orders/$id") },
                onHelp = onHelp,
            )
        }
        composable("orders/{id}") { entry ->
            OrderDetailScreen(viewModel, entry.arguments?.getString("id").orEmpty())
        }
    }
}
