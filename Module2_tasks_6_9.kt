package com.example.phone_1

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    PracticeScreen(Modifier.padding(innerPadding))
                }
            }
        }
    }
}

@Composable
fun PracticeScreen(modifier: Modifier = Modifier) {
    var task by rememberSaveable { mutableStateOf(8) }
    Column(modifier = modifier.fillMaxSize()) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            Button(onClick = { task = 6 }) { Text("6") }
            Button(onClick = { task = 7 }) { Text("7") }
            Button(onClick = { task = 8 }) { Text("8") }
        }
        Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
            when (task) {
                6 -> CircleScreen()
                7 -> ContactsScreen()
                8 -> WaterTracker()
            }
        }
    }
}

@Composable
fun CircleScreen(modifier: Modifier = Modifier) {
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(16.dp)) {
        FirstCircle()
        SecondCircle()
    }
}

@Composable
fun FirstCircle() {
    Box(modifier = Modifier.size(240.dp, 120.dp).background(Color.Black), contentAlignment = Alignment.TopEnd) {
        Image(
            painter = painterResource(R.drawable.circle),
            contentDescription = "Оранжевый круг",
            modifier = Modifier.size(48.dp)
        )
    }
}

@Composable
fun SecondCircle() {
    Box(modifier = Modifier.size(240.dp, 120.dp).background(Color.Blue), contentAlignment = Alignment.Center) {
        Image(
            painter = painterResource(R.drawable.circle),
            contentDescription = "Фиолетовый круг",
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.FillBounds,
            colorFilter = ColorFilter.tint(Color(0xFF7B1FA2))
        )
    }
}

@Preview(showBackground = true)
@Composable
fun CirclePreview() {
    MaterialTheme {
        CircleScreen()
    }
}

@Composable
fun ContactsScreen(modifier: Modifier = Modifier) {
    Column(modifier = modifier.verticalScroll(rememberScrollState()).padding(8.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        ContactColumn("Евгений", "Андреевич", "Лукашин", "+7 495 495 95 95", "г. Москва, 3-я улица Строителей, д. 25, кв. 12")
        ContactList()
        ContactRow()
    }
}

@Composable
fun ContactColumn(name: String, middle: String, surname: String, phone: String, address: String, modifier: Modifier = Modifier, alignment: Alignment.Horizontal = Alignment.Start) {
    Column(modifier = modifier, horizontalAlignment = alignment) {
        Text("Имя: $name", fontSize = 14.sp)
        Text("Отчество: $middle", fontSize = 14.sp)
        Text("Фамилия: $surname", fontSize = 14.sp)
        Text("Мобильный телефон: $phone", fontSize = 14.sp)
        Text("Адрес: $address", fontSize = 14.sp)
    }
}

@Composable
fun ContactList() {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        val card = Modifier.fillMaxWidth().background(Color.LightGray).padding(8.dp)
        ContactColumn("Евгений", "Андреевич", "Лукашин", "+7 495 495 95 95", "г. Москва, 3-я улица Строителей, д. 25, кв. 12", card, Alignment.CenterHorizontally)
        ContactColumn("Василий", "Егорович", "Кузякин", "—", "Ивановская область, дер. Куртово, д. 4", card, Alignment.CenterHorizontally)
        ContactColumn("Людмила", "Прокофьевна", "Калугина", "+7 495 788 78 78", "Москва, Большая Никитская, д. 43, кв. 290", card, Alignment.CenterHorizontally)
    }
}

@Composable
fun ContactRow() {
    Row(modifier = Modifier.fillMaxWidth().background(Color.LightGray).padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
        ContactColumn("Евгений", "Андреевич", "Лукашин", "+7 495 495 95 95", "г. Москва, 3-я улица Строителей, д. 25, кв. 12", Modifier.weight(1f), Alignment.CenterHorizontally)
        Image(painter = painterResource(android.R.drawable.btn_star_big_on), contentDescription = "Звезда", modifier = Modifier.size(32.dp))
    }
}

@Preview(showBackground = true)
@Composable
fun ContactsPreview() {
    MaterialTheme {
        ContactsScreen()
    }
}

@Composable
fun WaterTracker(modifier: Modifier = Modifier) {
    var waterCount by rememberSaveable { mutableStateOf(0) }
    var days by rememberSaveable { mutableStateOf(0) }
    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text("Трекер воды", fontSize = 32.sp, fontWeight = FontWeight.Bold, color = Color(0xFF365A92))
        Spacer(modifier = Modifier.height(24.dp))
        Text("$waterCount мл", fontSize = 48.sp, fontWeight = FontWeight.Bold)
        Spacer(modifier = Modifier.height(16.dp))
        Button(onClick = { waterCount += 250 }) {
            Text("+250 мл")
        }
        Button(onClick = {
            if (waterCount >= 1500) {
                days += 1
            } else {
                days = 0
            }
            waterCount = 0
        }) {
            Text("Завершить день")
        }
        Text("Дней подряд: $days")
    }
}

@Preview(showBackground = true)
@Composable
fun WaterPreview() {
    MaterialTheme {
        WaterTracker()
    }
}

/*
ЗАДАНИЕ 6. РЕСУРС. Скопируй XML ниже в app/src/main/res/drawable/circle.xml (без /* и */).

<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="48dp"
    android:height="48dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FF5722"
        android:pathData="M12,2a10,10 0,1,1 0,20a10,10 0,1,1 0,-20"/>
</vector>
*/

/*
ЗАДАНИЕ 9. UI-ТЕСТЫ. Скопируй Kotlin-код ниже в app/src/androidTest/java/com/example/phone_1/WaterTrackerTest.kt (без /* и */).

package com.example.phone_1

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Rule
import org.junit.Test

class WaterTrackerTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun addsWater() {
        rule.onNodeWithText("0 мл").assertIsDisplayed()
        rule.onNodeWithText("+250 мл").assertIsDisplayed().performClick()
        rule.onNodeWithText("250 мл").assertIsDisplayed()
        rule.onNodeWithText("+250 мл").performClick()
        rule.onNodeWithText("500 мл").assertIsDisplayed()
    }

    @Test
    fun finishesDay() {
        repeat(6) { rule.onNodeWithText("+250 мл").performClick() }
        rule.onNodeWithText("Завершить день").assertIsDisplayed().performClick()
        rule.onNodeWithText("0 мл").assertIsDisplayed()
        rule.onNodeWithText("Дней подряд: 1").assertIsDisplayed()
    }

    @Test
    fun resetsStreak() {
        rule.onNodeWithText("Дней подряд: 0").assertIsDisplayed()
        repeat(2) {
            repeat(6) { rule.onNodeWithText("+250 мл").performClick() }
            rule.onNodeWithText("Завершить день").performClick()
        }
        rule.onNodeWithText("Дней подряд: 2").assertIsDisplayed()
        rule.onNodeWithText("+250 мл").performClick()
        rule.onNodeWithText("Завершить день").performClick()
        rule.onNodeWithText("Дней подряд: 0").assertIsDisplayed()
    }
}
*/
