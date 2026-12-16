package com.example.phone_1

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import android.widget.Toast
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlin.random.Random

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    ShoppingCartScreen(Modifier.padding(innerPadding))
                }
            }
        }
    }
}

data class Product(val id: Int, val name: String, val price: Int)

@Composable
fun ShoppingCartScreen(modifier: Modifier = Modifier) {
    val context = LocalContext.current
    var products by remember {
        mutableStateOf(listOf(Product(0, "Товар #1", 100), Product(1, "Товар #2", 150), Product(2, "Товар #3", 56)))
    }
    val totalSum = products.sumOf { it.price }
    Column(modifier = modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
        for (product in products) {
            Text("${product.name} - ${product.price} рублей")
        }
        Spacer(modifier = Modifier.height(10.dp))
        Text("Товаров на сумму: $totalSum рублей")
        Button(onClick = {
            val oldSum = products.sumOf { it.price }
            val product = Product(products.size, "Товар #${products.size + 1}", Random.nextInt(0, 100))
            products = products + product
            if (oldSum <= 500 && products.sumOf { it.price } > 500) {
                Toast.makeText(context, "Доставка бесплатная!", Toast.LENGTH_SHORT).show()
            }
        }) {
            Text("Добавить товар")
        }
        if (products.isNotEmpty()) {
            Button(onClick = { products = products.dropLast(1) }) {
                Text("Удалить товар")
            }
        }
    }
}

@Preview(showBackground = true)
@Composable
fun ScreenPreview() {
    MaterialTheme {
        ShoppingCartScreen()
    }
}
