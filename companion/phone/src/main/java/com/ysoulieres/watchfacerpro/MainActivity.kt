package com.ysoulieres.watchfacerpro

import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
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
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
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
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Restore
import androidx.compose.material.icons.rounded.ShoppingBag
import androidx.compose.material.icons.rounded.Watch
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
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
import androidx.compose.runtime.collectAsState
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
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import java.util.Locale

private val Obsidian = Color(0xFF090A0E)
private val SlateSurface = Color(0xFF13151B)
private val SlateElevated = Color(0xFF1A1D26)
private val SlateBorder = Color(0xFF262A34)
private val RoseGold = Color(0xFFE8B696)
private val Ivory = Color(0xFFF2F1EA)
private val MutedText = Color(0xFFA0A5B1)
private val StatusGreen = Color(0xFF39C66B)
private val StatusAmber = Color(0xFFE5A024)
private val StatusRed = Color(0xFFDF4A4A)

private val ProColorScheme = darkColorScheme(
    primary = RoseGold,
    onPrimary = Obsidian,
    background = Obsidian,
    onBackground = Ivory,
    surface = SlateSurface,
    onSurface = Ivory,
)

private enum class CatalogFilter(val label: String) {
    ALL("All"),
    LIBRARY("Owned & Free"),
    STORE("Store"),
}

private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme(colorScheme = ProColorScheme) {
                Surface(modifier = Modifier.fillMaxSize(), color = Obsidian) {
                    WatchFacerProScreen()
                }
            }
        }
    }
}

@Composable
private fun WatchFacerProScreen() {
    val context = LocalContext.current
    val activity = remember(context) { context.findActivity() }
    val scope = rememberCoroutineScope()

    val catalog = remember { runCatching { WatchFaceCatalog.load(context) }.getOrDefault(emptyList()) }
    val paidProductIds = remember(catalog) {
        catalog.filter { it.isPaid && it.productId.isNotBlank() }.map { it.productId }.distinct()
    }

    val billingManager = remember(paidProductIds) { PlayBillingManager(context, paidProductIds) }
    val billingState by billingManager.state.collectAsState()

    var selectedFilter by remember { mutableStateOf(CatalogFilter.ALL) }
    var connection by remember { mutableStateOf(WatchConnection(checking = true)) }
    var pushState by remember { mutableStateOf<PushUiState>(PushUiState.Idle) }

    val wearClient = remember {
        WearPushClient(context) { incoming ->
            pushState = incoming
        }
    }

    DisposableEffect(wearClient, billingManager) {
        wearClient.startListening()
        billingManager.start()
        onDispose {
            wearClient.stopListening()
            billingManager.end()
        }
    }

    fun refreshWatch() {
        scope.launch {
            connection = connection.copy(checking = true)
            connection = wearClient.detectWatch()
        }
    }

    LaunchedEffect(Unit) { refreshWatch() }

    val filteredFaces = remember(catalog, selectedFilter, billingState.ownedProductIds) {
        when (selectedFilter) {
            CatalogFilter.ALL -> catalog
            CatalogFilter.LIBRARY -> catalog.filter { !it.isPaid || billingState.ownedProductIds.contains(it.productId) }
            CatalogFilter.STORE -> catalog.filter { it.isPaid && !billingState.ownedProductIds.contains(it.productId) }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Obsidian)
            .statusBarsPadding()
            .navigationBarsPadding(),
    ) {
        // Header
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 20.dp, end = 12.dp, top = 16.dp, bottom = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "WATCHFACERPRO",
                    color = RoseGold,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = 2.2.sp,
                )
                Spacer(Modifier.height(2.dp))
                Text(
                    text = "Watch Face Studio",
                    color = Ivory,
                    fontSize = 25.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
            IconButton(onClick = { billingManager.restorePurchases() }) {
                Icon(
                    imageVector = Icons.Rounded.Restore,
                    contentDescription = "Restore purchases",
                    tint = Ivory,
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
                        PushUiState.Success("", "Opened WatchFacerPro in the Play Store on your watch.")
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

        // Billing feedback banner (if present)
        val bannerMessage = billingState.errorMessage ?: billingState.statusMessage
        if (!bannerMessage.isNullOrBlank()) {
            Spacer(Modifier.height(10.dp))
            val isError = billingState.errorMessage != null
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp),
                colors = CardDefaults.cardColors(
                    containerColor = if (isError) Color(0xFF2B1517) else Color(0xFF14241B),
                ),
                border = BorderStroke(1.dp, if (isError) StatusRed.copy(alpha = 0.5f) else StatusGreen.copy(alpha = 0.45f)),
                shape = RoundedCornerShape(14.dp),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(
                        imageVector = if (isError) Icons.Rounded.ErrorOutline else Icons.Rounded.CheckCircle,
                        contentDescription = null,
                        tint = if (isError) StatusRed else StatusGreen,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(Modifier.width(10.dp))
                    Text(
                        text = bannerMessage,
                        color = Ivory,
                        fontSize = 12.sp,
                        lineHeight = 16.sp,
                    )
                }
            }
        }

        // Filter chips
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            CatalogFilter.entries.forEach { filter ->
                FilterChip(
                    selected = selectedFilter == filter,
                    onClick = { selectedFilter = filter },
                    label = { Text(filter.label, fontSize = 12.sp, fontWeight = FontWeight.Medium) },
                    colors = FilterChipDefaults.filterChipColors(
                        containerColor = SlateSurface,
                        labelColor = MutedText,
                        selectedContainerColor = RoseGold,
                        selectedLabelColor = Obsidian,
                    ),
                    border = FilterChipDefaults.filterChipBorder(
                        enabled = true,
                        selected = selectedFilter == filter,
                        borderColor = SlateBorder,
                        selectedBorderColor = RoseGold,
                    ),
                )
            }
        }

        // Watch face catalog
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(horizontal = 20.dp, vertical = 6.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            if (filteredFaces.isEmpty()) {
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = SlateSurface),
                        border = BorderStroke(1.dp, SlateBorder),
                        shape = RoundedCornerShape(18.dp),
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Text(
                                text = "All caught up",
                                color = Ivory,
                                fontSize = 16.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(
                                text = "No watch faces match this filter right now.",
                                color = MutedText,
                                fontSize = 13.sp,
                                textAlign = TextAlign.Center,
                            )
                        }
                    }
                }
            }

            items(filteredFaces, key = { it.slug }) { face ->
                val isOwned = !face.isPaid || billingState.ownedProductIds.contains(face.productId)
                val isPending = face.isPaid && billingState.pendingProductIds.contains(face.productId)
                val displayPrice = billingState.productPrices[face.productId] ?: face.suggestedPrice

                WatchFaceCard(
                    face = face,
                    isOwned = isOwned,
                    isPending = isPending,
                    displayPrice = displayPrice,
                    connection = connection,
                    pushState = pushState,
                    onPurchase = {
                        if (activity != null && face.productId.isNotBlank()) {
                            billingManager.clearMessages()
                            billingManager.launchPurchase(activity, face.productId)
                        }
                    },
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
                    text = "Purchases are handled securely by Google Play and stay linked to your Google account. " +
                        "Tap the restore icon anytime on a new phone. Wear OS 6 Watch Face Push supports 1 active pushed slot per app — " +
                        "pushing another watch face swaps it onto your watch seamlessly.",
                    color = MutedText,
                    fontSize = 11.sp,
                    lineHeight = 16.sp,
                    modifier = Modifier.padding(horizontal = 4.dp, vertical = 10.dp),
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
        connection.connectedNode != null -> "Install WatchFacerPro on your watch once to enable direct push."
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
                        Text("Install WatchFacerPro on Watch", fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun WatchFaceCard(
    face: WatchFaceItem,
    isOwned: Boolean,
    isPending: Boolean,
    displayPrice: String,
    connection: WatchConnection,
    pushState: PushUiState,
    onPurchase: () -> Unit,
    onPush: () -> Unit,
) {
    val context = LocalContext.current
    val previewBitmap = remember(face.previewAsset) { WatchFaceCatalog.loadPreview(context, face.previewAsset) }
    val sizeKb = String.format(Locale.US, "%.0f KB", face.sizeBytes / 1024.0)

    val isSending = pushState is PushUiState.Sending && pushState.slug == face.slug
    val isSuccess = pushState is PushUiState.Success && pushState.slug == face.slug
    val isError = pushState is PushUiState.Error && pushState.slug == face.slug
    val canPush = isOwned && connection.connectedNode != null && connection.hasWatchBridge && !isSending

    val badgeLabel = when {
        !face.isPaid -> "FREE • INCLUDED"
        isOwned -> "OWNED"
        isPending -> "PENDING"
        else -> "PRO • $displayPrice"
    }
    val badgeColor = when {
        !face.isPaid -> StatusGreen
        isOwned -> StatusGreen
        isPending -> StatusAmber
        else -> RoseGold
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = SlateSurface),
        border = BorderStroke(1.dp, if (face.isPaid && !isOwned) RoseGold.copy(alpha = 0.45f) else SlateBorder),
        shape = RoundedCornerShape(22.dp),
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = face.category.uppercase(Locale.US),
                    color = MutedText,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.SemiBold,
                    letterSpacing = 1.4.sp,
                )
                Surface(
                    color = badgeColor.copy(alpha = 0.16f),
                    border = BorderStroke(1.dp, badgeColor.copy(alpha = 0.5f)),
                    shape = RoundedCornerShape(999.dp),
                ) {
                    Text(
                        text = badgeLabel,
                        color = badgeColor,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.8.sp,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
                    )
                }
            }

            Spacer(Modifier.height(10.dp))

            if (previewBitmap != null) {
                Box(contentAlignment = Alignment.Center) {
                    Image(
                        bitmap = previewBitmap.asImageBitmap(),
                        contentDescription = face.displayName,
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .size(216.dp)
                            .padding(vertical = 4.dp),
                    )
                }
            }

            Spacer(Modifier.height(10.dp))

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
                    textAlign = TextAlign.Center,
                )
            }

            if (face.features.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    face.features.forEach { feat ->
                        Surface(
                            color = SlateElevated,
                            border = BorderStroke(1.dp, SlateBorder),
                            shape = RoundedCornerShape(999.dp),
                        ) {
                            Text(
                                text = feat,
                                color = Ivory.copy(alpha = 0.88f),
                                fontSize = 11.sp,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
                            )
                        }
                    }
                }
            }

            Spacer(Modifier.height(16.dp))

            when {
                isOwned -> {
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
                }
                isPending -> {
                    Button(
                        onClick = {},
                        enabled = false,
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(48.dp),
                        shape = RoundedCornerShape(14.dp),
                        colors = ButtonDefaults.buttonColors(
                            disabledContainerColor = SlateBorder,
                            disabledContentColor = StatusAmber,
                        ),
                    ) {
                        Icon(Icons.Rounded.Lock, null, modifier = Modifier.size(17.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Payment Pending…", fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                    }
                }
                else -> {
                    Button(
                        onClick = onPurchase,
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(48.dp),
                        shape = RoundedCornerShape(14.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = RoseGold,
                            contentColor = Obsidian,
                        ),
                    ) {
                        Icon(Icons.Rounded.ShoppingBag, null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Unlock • $displayPrice", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                    }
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
