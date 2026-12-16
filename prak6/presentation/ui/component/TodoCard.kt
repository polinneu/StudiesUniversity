package com.example.todolist.presentation.ui.component

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import com.example.todolist.domain.model.TodoItem

@Composable
fun TodoCard(todo: TodoItem, onOpen: () -> Unit, onToggle: () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth().clickable(onClick = onOpen).testTag("todo-${todo.id}")) {
        Row(modifier = Modifier.padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = todo.isCompleted, onCheckedChange = { onToggle() }, modifier = Modifier.testTag("check-${todo.id}"))
            Column {
                Text(todo.title, style = MaterialTheme.typography.titleMedium)
                Text(todo.description)
            }
        }
    }
}
