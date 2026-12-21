package com.alad1nks.startkmp.core.domain

import com.alad1nks.startkmp.core.model.ThemeMode
import kotlinx.coroutines.flow.Flow

interface GetDarkTheme {
    operator fun invoke(): Flow<ThemeMode>
}
