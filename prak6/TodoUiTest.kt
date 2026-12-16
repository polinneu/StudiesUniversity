package com.example.todolist

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Rule
import org.junit.Test

class TodoUiTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun showsAllTodos() {
        rule.onNodeWithText("Купить молоко").assertIsDisplayed()
        rule.onNodeWithText("Позвонить маме").assertIsDisplayed()
        rule.onNodeWithText("Сделать ДЗ по Android").assertIsDisplayed()
    }

    @Test
    fun checkboxChangesStatus() {
        rule.onNodeWithTag("check-1").assertIsOff().performClick().assertIsOn()
        rule.onNodeWithTag("check-1").performClick().assertIsOff()
    }

    @Test
    fun navigationWorks() {
        rule.onNodeWithTag("todo-1").performClick()
        rule.onNodeWithText("Купить молоко").assertIsDisplayed()
        rule.onNodeWithText("2 литра, обезжиренное").assertIsDisplayed()
        rule.onNodeWithText("Не выполнено").assertIsDisplayed()
        rule.onNodeWithText("Назад").performClick()
        rule.onNodeWithText("Позвонить маме").assertIsDisplayed()
    }
}
