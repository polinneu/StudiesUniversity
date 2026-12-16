package com.example.phone_1

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.material3.windowsizeclass.ExperimentalMaterial3WindowSizeClassApi
import androidx.compose.material3.windowsizeclass.WindowWidthSizeClass
import androidx.compose.material3.windowsizeclass.calculateWindowSizeClass
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.ViewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

class MainActivity : ComponentActivity() {
    private val TAG = "MainActivity"
    private val model: CounterViewModel by viewModels()

    @OptIn(ExperimentalMaterial3WindowSizeClassApi::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Log.d(TAG, "onCreate")
        enableEdgeToEdge()
        setContent {
            val windowSize = calculateWindowSizeClass(this)
            MaterialTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    PracticeScreen(model, windowSize.widthSizeClass, Modifier.padding(innerPadding))
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        Log.d(TAG, "onStart")
    }

    override fun onResume() {
        super.onResume()
        Log.d(TAG, "onResume")
    }

    override fun onPause() {
        super.onPause()
        Log.d(TAG, "onPause")
    }

    override fun onStop() {
        super.onStop()
        Log.d(TAG, "onStop")
    }

    override fun onDestroy() {
        super.onDestroy()
        Log.d(TAG, "onDestroy")
    }
}

@Composable
fun PracticeScreen(model: CounterViewModel, width: WindowWidthSizeClass, modifier: Modifier = Modifier) {
    var task by rememberSaveable { mutableStateOf(3) }
    Column(modifier = modifier.fillMaxSize()) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            Button(onClick = { task = 3 }) { Text("3") }
            Button(onClick = { task = 4 }) { Text("4") }
            Button(onClick = { task = 5 }) { Text("5") }
            Button(onClick = { task = 6 }) { Text("6") }
        }
        Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
            when (task) {
                3 -> LifecycleScreen()
                4 -> CounterScreen(model)
                5 -> NavigationScreen()
                6 -> AdaptiveScreen(width)
            }
        }
    }
}

@Composable
fun LifecycleScreen(modifier: Modifier = Modifier) {
    Box(modifier = modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Text("Открой Logcat")
    }
}

@Preview(showBackground = true)
@Composable
fun LifecyclePreview() {
    MaterialTheme {
        LifecycleScreen()
    }
}

class CounterViewModel : ViewModel() {
    var count by mutableStateOf(0)
        private set

    fun increase() {
        count += 1
    }
}

@Composable
fun CounterScreen(model: CounterViewModel, modifier: Modifier = Modifier) {
    Column(modifier = modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Text("Счётчик: ${model.count}", fontSize = 28.sp)
        Spacer(modifier = Modifier.height(16.dp))
        Button(onClick = { model.increase() }) {
            Text("+1")
        }
    }
}

@Preview(showBackground = true)
@Composable
fun CounterPreview() {
    MaterialTheme {
        CounterScreen(CounterViewModel())
    }
}

@Composable
fun NavigationScreen(modifier: Modifier = Modifier) {
    val navController = rememberNavController()
    NavHost(navController = navController, startDestination = "Home", modifier = modifier.fillMaxSize()) {
        composable("Home") {
            Column(modifier = Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                Text("Home", fontSize = 28.sp)
                Button(onClick = { navController.navigate("Details") }) {
                    Text("Подробнее")
                }
            }
        }
        composable("Details") {
            Column(modifier = Modifier.fillMaxSize().padding(16.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                Text("Details", fontSize = 28.sp)
                Text("Это второй экран приложения")
                Button(onClick = { navController.popBackStack() }) {
                    Text("Назад")
                }
            }
        }
    }
}

@Preview(showBackground = true)
@Composable
fun NavigationPreview() {
    MaterialTheme {
        NavigationScreen()
    }
}

@Composable
fun AdaptiveScreen(width: WindowWidthSizeClass, modifier: Modifier = Modifier) {
    when (width) {
        WindowWidthSizeClass.Compact -> {
            Column(modifier = modifier.fillMaxSize().padding(16.dp)) {
                ListPanel()
                Spacer(modifier = Modifier.height(16.dp))
                DetailPanel()
            }
        }
        WindowWidthSizeClass.Medium, WindowWidthSizeClass.Expanded -> {
            Row(modifier = modifier.fillMaxSize().padding(16.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                Column(modifier = Modifier.weight(1f)) { ListPanel() }
                Column(modifier = Modifier.weight(1f)) { DetailPanel() }
            }
        }
        else -> {
            Column(modifier = modifier.padding(16.dp)) {
                ListPanel()
                DetailPanel()
            }
        }
    }
}

@Composable
fun ListPanel() {
    Text("Список", fontSize = 24.sp)
    Text("Элемент 1")
    Text("Элемент 2")
}

@Composable
fun DetailPanel() {
    Text("Детали", fontSize = 24.sp)
    Text("Описание элемента")
}

@Preview(name = "Compact", showBackground = true, widthDp = 360, heightDp = 640)
@Composable
fun CompactPreview() {
    MaterialTheme {
        AdaptiveScreen(WindowWidthSizeClass.Compact)
    }
}

@Preview(name = "Expanded", showBackground = true, widthDp = 900, heightDp = 640)
@Composable
fun ExpandedPreview() {
    MaterialTheme {
        AdaptiveScreen(WindowWidthSizeClass.Expanded)
    }
}
