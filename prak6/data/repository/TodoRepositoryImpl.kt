package com.example.todolist.data.repository

import com.example.todolist.data.model.TodoItemDto
import com.example.todolist.domain.model.TodoItem
import com.example.todolist.domain.repository.TodoRepository

class TodoRepositoryImpl(source: List<TodoItemDto>) : TodoRepository {
    private var todos = source.map { TodoItem(it.id, it.title, it.description, it.isCompleted) }

    override suspend fun getTodos(): List<TodoItem> = todos

    override suspend fun toggleTodo(id: Int) {
        todos = todos.map { todo ->
            if (todo.id == id) {
                todo.copy(isCompleted = !todo.isCompleted)
            } else {
                todo
            }
        }
    }
}
