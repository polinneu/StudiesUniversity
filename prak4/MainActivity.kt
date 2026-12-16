package com.example.phone_1

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import com.example.phone_1.ui.theme.AppTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            AppTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    PracticeScreen(Modifier.padding(innerPadding))
                }
            }
        }
    }
}

@Composable
fun PracticeScreen(modifier: Modifier = Modifier) {
    var task by rememberSaveable { mutableStateOf(1) }
    Column(modifier = modifier.fillMaxSize()) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            Button(onClick = { task = 1 }) { Text("1") }
            Button(onClick = { task = 2 }) { Text("2") }
        }
        Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
            if (task == 1) {
                CardsScreen()
            } else {
                ThemeScreen()
            }
        }
    }
}

data class ListCard(val title: String, val description: String, val image: Int)

val cards = listOf(
    ListCard("Камера", "Сделать фотографию", android.R.drawable.ic_menu_camera),
    ListCard("Галерея", "Посмотреть изображения", android.R.drawable.ic_menu_gallery),
    ListCard("Карта", "Найти место", android.R.drawable.ic_menu_mapmode),
    ListCard("Поиск", "Найти информацию", android.R.drawable.ic_menu_search),
    ListCard("Календарь", "Посмотреть события", android.R.drawable.ic_menu_my_calendar),
    ListCard("Звонок", "Позвонить", android.R.drawable.ic_menu_call),
    ListCard("Избранное", "Любимые записи", android.R.drawable.btn_star_big_on),
    ListCard("Помощь", "Открыть справку", android.R.drawable.ic_menu_help)
)

@Composable
fun CardsScreen(modifier: Modifier = Modifier) {
    LazyColumn(modifier = modifier.fillMaxSize(), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(cards) { card ->
            Card(modifier = Modifier.fillMaxWidth(), shape = MaterialTheme.shapes.medium) {
                Row(modifier = Modifier.fillMaxWidth().height(108.dp).padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Image(painter = painterResource(card.image), contentDescription = card.title, modifier = Modifier.size(64.dp))
                    Column(modifier = Modifier.padding(start = 12.dp)) {
                        Text(card.title, style = MaterialTheme.typography.titleLarge)
                        Text(card.description, style = MaterialTheme.typography.bodyLarge)
                    }
                }
            }
        }
    }
}

@Preview(showBackground = true)
@Composable
fun CardsPreview() {
    AppTheme {
        CardsScreen()
    }
}

@Composable
fun ThemeScreen(modifier: Modifier = Modifier) {
    Column(modifier = modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Моя тема", style = MaterialTheme.typography.titleLarge)
        Card(shape = MaterialTheme.shapes.large) {
            Text("Цвета, шрифты и формы", modifier = Modifier.padding(24.dp), style = MaterialTheme.typography.bodyLarge)
        }
        Button(onClick = {}, shape = MaterialTheme.shapes.medium) {
            Text("Кнопка")
        }
    }
}

@Preview(showBackground = true)
@Composable
fun ThemePreview() {
    AppTheme {
        ThemeScreen()
    }
}
