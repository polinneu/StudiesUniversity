package com.example.todolist

import com.example.todolist.data.model.TodoItemDto
import com.example.todolist.data.repository.TodoRepositoryImpl
import com.example.todolist.domain.repository.TodoRepository
import com.example.todolist.domain.usecase.GetTodosUseCase
import com.example.todolist.domain.usecase.ToggleTodoUseCase

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TodoUseCaseTest {
    private fun makeRepository(): TodoRepository {
        return TodoRepositoryImpl(listOf(
            TodoItemDto(1, "Купить молоко", "2 литра, обезжиренное", false),
            TodoItemDto(2, "Позвонить маме", "Спросить про выходные", true),
            TodoItemDto(3, "Сделать ДЗ по Android", "Clean Architecture + Compose", false)
        ))
    }

    @Test
    fun getTodosReturnsThreeTasks() {
        runBlocking {
            val getTodos = GetTodosUseCase(makeRepository())
            assertEquals(3, getTodos().size)
        }
    }

    @Test
    fun toggleChangesStatus() {
        runBlocking {
            val repository = makeRepository()
            val getTodos = GetTodosUseCase(repository)
            val toggle = ToggleTodoUseCase(repository)
            assertFalse(getTodos().first().isCompleted)
            toggle(1)
            assertTrue(getTodos().first().isCompleted)
            toggle(1)
            assertFalse(getTodos().first().isCompleted)
        }
    }
}
