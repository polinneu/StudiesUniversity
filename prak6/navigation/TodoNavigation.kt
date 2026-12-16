package com.example.todolist.navigation

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.todolist.presentation.ui.screen.TodoDetailScreen
import com.example.todolist.presentation.ui.screen.TodoListScreen
import com.example.todolist.presentation.viewmodel.TodoViewModel

@Composable
fun TodoNavigation(model: TodoViewModel, modifier: Modifier = Modifier) {
    val navController = rememberNavController()
    NavHost(navController = navController, startDestination = "list", modifier = modifier.fillMaxSize()) {
        composable("list") {
            TodoListScreen(model.todos, { id -> navController.navigate("detail/$id") }, { id -> model.toggle(id) })
        }
        composable("detail/{id}", arguments = listOf(navArgument("id") { type = NavType.IntType })) { entry ->
            val id = entry.arguments?.getInt("id")
            val todo = model.todos.find { it.id == id }
            if (todo != null) {
                TodoDetailScreen(todo) { navController.popBackStack() }
            }
        }
    }
}
