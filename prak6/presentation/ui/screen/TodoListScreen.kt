package com.example.todolist.presentation.ui.screen

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.example.todolist.domain.model.TodoItem
import com.example.todolist.presentation.ui.component.TodoCard

@Composable
fun TodoListScreen(todos: List<TodoItem>, onOpen: (Int) -> Unit, onToggle: (Int) -> Unit) {
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        items(todos) { todo ->
            TodoCard(todo, { onOpen(todo.id) }, { onToggle(todo.id) })
        }
    }
}

@Preview(showBackground = true)
@Composable
fun TodoPreview() {
    MaterialTheme {
        TodoListScreen(listOf(TodoItem(1, "Купить молоко", "2 литра, обезжиренное", false)), {}, {})
    }
}
