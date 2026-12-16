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
