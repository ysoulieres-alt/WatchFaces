package com.ysoulieres.watchfaceshub

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Watch
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import java.util.Locale

private val Obsidian = Color(0xFF090A0E)
private val SlateSurface = Color(0xFF13151B)
private val SlateBorder = Color(0xFF262A34)
private val RoseGold = Color(0xFFE8B696)
private val Ivory = Color(0xFFF2F1EA)
private val MutedText = Color(0xFFA0A5B1)
private val StatusGreen = Color(0xFF39C66B)
private val StatusRed = Color(0xFFDF4A4A)

private val HubColorScheme = darkColorScheme(
    primary = RoseGold,
    onPrimary = Obsidian,
    background = Obsidian,
    onBackground = Ivory,
    surface = SlateSurface,
    onSurface = Ivory,
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme(colorScheme = HubColorScheme) {
                Surface(modifier = Modifier.fillMaxSize(), color = Obsidian) {
                    WatchFacesHubScreen()
                }
            }
        }
    }
}

@Composable
private fun WatchFacesHubScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    val catalog = remember { runCatching { WatchFaceCatalog.load(context) }.getOrDefault(emptyList()) }
    var connection by remember { mutableStateOf(WatchConnection(checking = true)) }
    var pushState by remember { mutableStateOf<PushUiState>(PushUiState.Idle) }

    val wearClient = remember {
        WearPushClient(context) { incoming ->
            pushState = incoming
        }
    }

    DisposableEffect(wearClient) {
        wearClient.startListening()
        onDispose { wearClient.stopListening() }
    }

    fun refreshWatch() {
        scope.launch {
            connection = connection.copy(checking = true)
            connection = wearClient.detectWatch()
        }
    }

    LaunchedEffect(Unit) { refreshWatch() }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Obsidian)
            .statusBarsPadding(),
    ) {
        // Header
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "WATCHFACES HUB",
                    color = RoseGold,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = 2.sp,
                )
                Spacer(Modifier.height(2.dp))
                Text(
                    text = "Push to Watch",
                    color = Ivory,
                    fontSize = 26.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
            IconButton(onClick = { refreshWatch() }) {
                Icon(
                    imageVector = Icons.Rounded.Refresh,
                    contentDescription = "Refresh watch connection",
                    tint = Ivory,
                )
            }
        }

        // Connected watch status card
        WatchStatusCard(
            connection = connection,
            onInstallBridge = {
                val node = connection.connectedNode ?: return@WatchStatusCard
                scope.launch {
                    val res = wearClient.openPlayStoreOnWatch(node)
                    pushState = if (res.isSuccess) {
                        PushUiState.Success("", "Opened WatchFaces Hub in the Play Store on your watch.")
                    } else {
                        PushUiState.Error("", "Could not open Play Store on watch: ${res.exceptionOrNull()?.localizedMessage}")
                    }
                }
            },
            onOpenBridge = {
                val node = connection.connectedNode ?: return@WatchStatusCard
                scope.launch {
                    wearClient.openWatchBridgeOnWatch(node)
                }
            },
        )

        Spacer(Modifier.height(8.dp))

        // Watch face gallery
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(horizontal = 20.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            items(catalog, key = { it.slug }) { face ->
                WatchFaceCard(
                    face = face,
                    connection = connection,
                    pushState = pushState,
                    onPush = {
                        val node = connection.connectedNode ?: return@WatchFaceCard
                        scope.launch {
                            pushState = PushUiState.Sending(face.slug, "Transferring to ${node.displayName}…")
                            val result = wearClient.pushWatchFace(node, face)
                            if (result.isFailure) {
                                pushState = PushUiState.Error(
                                    face.slug,
                                    result.exceptionOrNull()?.localizedMessage ?: "Transfer failed.",
                                )
                            } else {
                                pushState = PushUiState.Sending(face.slug, "Installing on watch…")
                            }
                        }
                    },
                )
            }

            item {
                Spacer(Modifier.height(4.dp))
                Text(
                    text = "Wear OS 6 Watch Face Push supports 1 active pushed slot per companion app. " +
                        "Pushing another face from this hub swaps it in cleanly.",
                    color = MutedText,
                    fontSize = 12.sp,
                    lineHeight = 17.sp,
                    modifier = Modifier.padding(horizontal = 4.dp, vertical = 8.dp),
                )
            }
        }
    }
}

@Composable
private fun WatchStatusCard(
    connection: WatchConnection,
    onInstallBridge: () -> Unit,
    onOpenBridge: () -> Unit,
) {
    val dotColor = when {
        connection.checking -> MutedText
        connection.hasWatchBridge -> StatusGreen
        connection.connectedNode != null -> RoseGold
        else -> StatusRed
    }
    val title = when {
        connection.checking -> "Checking connected watch…"
        connection.hasWatchBridge -> "${connection.connectedNode?.displayName ?: "Watch"} — Bridge Ready"
        connection.connectedNode != null -> "${connection.connectedNode.displayName} — Bridge Not Installed"
        else -> "No Wear OS watch detected"
    }
    val subtitle = when {
        connection.hasWatchBridge -> "Ready for 1-tap Watch Face Push (Wear OS 6+)."
        connection.connectedNode != null -> "Install WatchFaces Hub on your watch once to enable direct push."
        else -> "Pair a Wear OS 6+ watch over Bluetooth or Wi-Fi and tap refresh."
    }

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp),
        colors = CardDefaults.cardColors(containerColor = SlateSurface),
        border = BorderStroke(1.dp, SlateBorder),
        shape = RoundedCornerShape(18.dp),
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    modifier = Modifier
                        .size(10.dp)
                        .clip(CircleShape)
                        .background(dotColor),
                )
                Spacer(Modifier.width(10.dp))
                Icon(
                    imageVector = Icons.Rounded.Watch,
                    contentDescription = null,
                    tint = Ivory,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    text = title,
                    color = Ivory,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                )
            }
            Spacer(Modifier.height(6.dp))
            Text(
                text = subtitle,
                color = MutedText,
                fontSize = 12.sp,
                lineHeight = 16.sp,
            )
            if (connection.connectedNode != null) {
                Spacer(Modifier.height(10.dp))
                if (connection.hasWatchBridge) {
                    OutlinedButton(
                        onClick = onOpenBridge,
                        border = BorderStroke(1.dp, SlateBorder),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                    ) {
                        Text("Open Bridge on Watch", color = Ivory, fontSize = 12.sp)
                    }
                } else {
                    Button(
                        onClick = onInstallBridge,
                        colors = ButtonDefaults.buttonColors(containerColor = RoseGold, contentColor = Obsidian),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
                    ) {
                        Text("Install Bridge on Watch", fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                    }
                }
            }
        }
    }
}

@Composable
private fun WatchFaceCard(
    face: WatchFaceItem,
    connection: WatchConnection,
    pushState: PushUiState,
    onPush: () -> Unit,
) {
    val context = LocalContext.current
    val previewBitmap = remember(face.previewAsset) { WatchFaceCatalog.loadPreview(context, face.previewAsset) }
    val sizeKb = String.format(Locale.US, "%.0f KB", face.sizeBytes / 1024.0)

    val isSending = pushState is PushUiState.Sending && pushState.slug == face.slug
    val isSuccess = pushState is PushUiState.Success && pushState.slug == face.slug
    val isError = pushState is PushUiState.Error && pushState.slug == face.slug
    val canPush = connection.connectedNode != null && connection.hasWatchBridge && !isSending

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = SlateSurface),
        border = BorderStroke(1.dp, SlateBorder),
        shape = RoundedCornerShape(22.dp),
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            if (previewBitmap != null) {
                Image(
                    bitmap = previewBitmap.asImageBitmap(),
                    contentDescription = face.displayName,
                    contentScale = ContentScale.Fit,
                    modifier = Modifier
                        .size(220.dp)
                        .padding(vertical = 4.dp),
                )
            }

            Spacer(Modifier.height(12.dp))

            Text(
                text = face.displayName,
                color = Ivory,
                fontSize = 22.sp,
                fontWeight = FontWeight.Bold,
            )
            Spacer(Modifier.height(4.dp))
            Text(
                text = "v${face.versionName}  •  WFF v${face.wffVersion}  •  $sizeKb",
                color = RoseGold,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
            )
            if (face.description.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                Text(
                    text = face.description,
                    color = MutedText,
                    fontSize = 13.sp,
                    lineHeight = 18.sp,
                )
            }

            Spacer(Modifier.height(16.dp))

            Button(
                onClick = onPush,
                enabled = canPush,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(48.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = RoseGold,
                    contentColor = Obsidian,
                    disabledContainerColor = SlateBorder,
                    disabledContentColor = MutedText,
                ),
            ) {
                if (isSending) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(18.dp),
                        strokeWidth = 2.dp,
                        color = Obsidian,
                    )
                    Spacer(Modifier.width(10.dp))
                    Text((pushState as PushUiState.Sending).label, fontWeight = FontWeight.SemiBold)
                } else {
                    Text("Push to Watch", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                }
            }

            if (isSuccess) {
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.CheckCircle, null, tint = StatusGreen, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = (pushState as PushUiState.Success).message,
                        color = StatusGreen,
                        fontSize = 12.sp,
                    )
                }
            } else if (isError) {
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.ErrorOutline, null, tint = StatusRed, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = (pushState as PushUiState.Error).message,
                        color = StatusRed,
                        fontSize = 12.sp,
                    )
                }
            }
        }
    }
}
