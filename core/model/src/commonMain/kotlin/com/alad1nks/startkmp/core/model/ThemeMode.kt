package com.alad1nks.startkmp.core.model

enum class ThemeMode(val darkTheme: Boolean?) {
    SYSTEM(null),
    LIGHT(false),
    DARK(true),
    ;

    companion object {
        fun fromDarkTheme(value: Boolean?): ThemeMode = entries.first { it.darkTheme == value }
    }
}
