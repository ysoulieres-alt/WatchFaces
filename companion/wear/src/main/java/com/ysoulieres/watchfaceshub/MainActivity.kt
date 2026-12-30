package com.ysoulieres.watchfaceshub

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.wear.compose.material.Button
import androidx.wear.compose.material.ButtonDefaults
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import androidx.wear.remote.interactions.RemoteActivityHelper
import androidx.wear.watchfacepush.WatchFacePushManagerFactory
import com.google.android.gms.wearable.Wearable
import kotlinx.coroutines.guava.await
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await

private val WearObsidian = Color(0xFF090A0E)
private val WearRoseGold = Color(0xFFE8B696)
private val WearIvory = Color(0xFFF2F1EA)
private val WearMuted = Color(0xFFA0A5B1)
private val WearGreen = Color(0xFF39C66B)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                WearBridgeScreen()
            }
        }
    }
}

@Composable
private fun WearBridgeScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var hasPermission by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, WatchFacePrefs.PERM_SET_ACTIVE) ==
                PackageManager.PERMISSION_GRANTED,
        )
    }
    var statusText by remember { mutableStateOf("Ready for phone push") }
    var activeLabel by remember { mutableStateOf<String?>(null) }

    val permLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        hasPermission = granted
        statusText = if (granted) {
            "Auto-activate enabled"
        } else {
            "Denied — select face in picker"
        }
    }

    LaunchedEffect(Unit) {
        val prefs = context.getSharedPreferences(WatchFacePrefs.PREFS_NAME, Context.MODE_PRIVATE)
        val fallbackName = context.getString(R.string.default_wf_name)
        val installedName = prefs.getString(WatchFacePrefs.KEY_LAST_NAME, fallbackName) ?: fallbackName
        runCatching {
            val manager = WatchFacePushManagerFactory.createWatchFacePushManager(context)
            val list = manager.listWatchFaces()
            val slot = list.installedWatchFaceDetails.firstOrNull()
            if (slot != null) {
                val active = runCatching { manager.isWatchFaceActive(slot.packageName) }.getOrDefault(false)
                activeLabel = if (active) "$installedName (Active)" else "$installedName (Installed)"
            } else {
                activeLabel = "No face in slot"
            }
        }.onFailure {
            activeLabel = installedName
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(WearObsidian)
            .padding(horizontal = 18.dp, vertical = 20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text(
            text = "WATCHFACES HUB",
            color = WearRoseGold,
            fontSize = 10.sp,
            fontWeight = FontWeight.Bold,
            letterSpacing = 1.5.sp,
        )
        Spacer(Modifier.height(4.dp))
        Text(
            text = activeLabel ?: "Bridge Ready",
            color = WearIvory,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(4.dp))
        Text(
            text = statusText,
            color = if (hasPermission) WearGreen else WearMuted,
            fontSize = 11.sp,
            textAlign = TextAlign.Center,
        )

        Spacer(Modifier.height(10.dp))

        if (!hasPermission) {
            Button(
                onClick = { permLauncher.launch(WatchFacePrefs.PERM_SET_ACTIVE) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(36.dp),
                colors = ButtonDefaults.buttonColors(
                    backgroundColor = WearRoseGold,
                    contentColor = WearObsidian,
                ),
            ) {
                Text("Allow Auto-Activate", fontSize = 11.sp, fontWeight = FontWeight.Bold)
            }
            Spacer(Modifier.height(6.dp))
        }

        Button(
            onClick = {
                scope.launch {
                    runCatching {
                        val node = Wearable.getNodeClient(context).connectedNodes.await()
                            .firstOrNull { it.isNearby }
                        val intent = Intent(Intent.ACTION_VIEW)
                            .addCategory(Intent.CATEGORY_BROWSABLE)
                            .setData(Uri.parse("market://details?id=${context.packageName}"))
                        RemoteActivityHelper(context).startRemoteActivity(intent, node?.id).await()
                        statusText = "Opened on phone"
                    }.onFailure {
                        statusText = "Open hub on phone"
                    }
                }
            },
            modifier = Modifier
                .fillMaxWidth()
                .height(34.dp),
            colors = ButtonDefaults.buttonColors(
                backgroundColor = Color(0xFF232732),
                contentColor = WearIvory,
            ),
        ) {
            Text("Open on Phone", fontSize = 11.sp)
        }
    }
}
