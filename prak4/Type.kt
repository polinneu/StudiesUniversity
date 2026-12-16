package com.example.phone_1.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.sp

@Composable
fun appTypography(): Typography {
    val context = LocalContext.current
    val fontId = context.resources.getIdentifier("roboto_regular", "font", context.packageName)
    val appFont = if (fontId != 0) FontFamily(Font(fontId)) else FontFamily.Serif
    return Typography(
        bodyLarge = TextStyle(fontFamily = appFont, fontSize = 16.sp),
        titleLarge = TextStyle(fontFamily = appFont, fontSize = 26.sp),
        labelLarge = TextStyle(fontFamily = appFont, fontSize = 16.sp)
    )
}
