using System.Globalization;
using System.Media;
using CafeAdmin.Data.Infrastructure;
using CafeAdmin.Data.Models;
using CafeAdmin.Data.Requests;
using CafeAdmin.Data.Services;
using MenuItem = CafeAdmin.Data.Models.MenuItem;

namespace CafeAdmin.UI;

public class Form1 : Form
{
    // ===== Backend ayarları =====
    private const string ApiBaseUrl = "http://127.0.0.1:8000";
    private const string BusinessId = "74fc60d2-2c22-4baf-9328-ed75d82b6485";

    private readonly CafeAdminServices _services;
    private readonly SemaphoreSlim _lock = new(1, 1);
    private readonly System.Windows.Forms.Timer _timer = new() { Interval = 15000 };
    private readonly Font _bold;

    private DashboardData? _data;
    private bool _filling;
    private bool _settingsLoaded;
    private bool _firstLoad = true;
    private HashSet<string> _seenOpenOrders = new();

    // Başlıq
    private Label lblBusinessName = null!, lblBotStatus = null!;
    private Button btnRefresh = null!, btnToggleBot = null!;
    private ToolStripStatusLabel lblStatus = null!;
    private TabControl tabMain = null!;

    // Sifarişlər
    private DataGridView dgvOrders = null!;
    private CheckBox chkOnlyPending = null!;

    // Rezervasiyalar
    private DataGridView dgvReservations = null!;
    private CheckBox chkHideCancelled = null!;

    // Menyu
    private DataGridView dgvMenu = null!;
    private TextBox txtMenuSearch = null!, txtMenuName = null!, txtMenuTags = null!;
    private NumericUpDown numMenuPrice = null!;

    // Söhbətlər
    private SplitContainer splitChats = null!;
    private DataGridView dgvConversations = null!;
    private Label lblChatInfo = null!;
    private RichTextBox rtbChat = null!;

    // Analitika
    private Label lblSummary = null!;
    private DataGridView dgvTopics = null!;

    // Ayarlar
    private TextBox txtBizName = null!, txtBizAddress = null!, txtWorkingHours = null!, txtMenuUrl = null!,
                    txtLocationUrl = null!, txtLatitude = null!, txtLongitude = null!, txtBotInstructions = null!;

    public Form1()
    {
        AutoScaleDimensions = new SizeF(96F, 96F);
        AutoScaleMode = AutoScaleMode.Dpi;
        Text = "BELGIAN - Admin Panel";
        Size = new Size(1200, 720);
        MinimumSize = new Size(1000, 600);
        StartPosition = FormStartPosition.CenterScreen;
        _bold = new Font(Font, FontStyle.Bold);

        _services = new CafeAdminServices(new ApiSettings
        {
            BaseUrl = Environment.GetEnvironmentVariable("CAFE_API_URL") ?? ApiBaseUrl,
            BusinessId = BusinessId,
            ApiKey = LoadApiKey()
        });

        BuildUi();

        Load += async (_, _) =>
        {
            try { splitChats.SplitterDistance = Math.Max(150, Math.Min(480, splitChats.Width - 300)); } catch { }
            await RefreshAsync(true);
            _timer.Start();
        };
        _timer.Tick += async (_, _) => await RefreshAsync(false);
        FormClosed += (_, _) => { _timer.Stop(); _services.Dispose(); };
    }

    /// <summary>API açarı kodda yazılmır: CAFE_API_KEY mühit dəyişəni və ya exe-nin yanındakı apikey.txt.</summary>
    private static string LoadApiKey()
    {
        var env = Environment.GetEnvironmentVariable("CAFE_API_KEY");
        if (!string.IsNullOrWhiteSpace(env)) return env.Trim();
        var path = Path.Combine(AppContext.BaseDirectory, "apikey.txt");
        return File.Exists(path) ? File.ReadAllText(path).Trim() : "";
    }

    // =====================================================================
    //  UI qurulumu
    // =====================================================================
    private void BuildUi()
    {
        SuspendLayout();

        tabMain = new TabControl { Dock = DockStyle.Fill };
        var tabOrders = new TabPage("Sifarişlər");
        var tabReservations = new TabPage("Rezervasiyalar");
        var tabMenu = new TabPage("Menyu");
        var tabChats = new TabPage("Söhbətlər & Admin");
        var tabAnalytics = new TabPage("Sorğu analitikası");
        var tabSettings = new TabPage("Bot ayarları");
        tabMain.TabPages.AddRange(new[] { tabOrders, tabReservations, tabMenu, tabChats, tabAnalytics, tabSettings });

        BuildOrdersTab(tabOrders);
        BuildReservationsTab(tabReservations);
        BuildMenuTab(tabMenu);
        BuildChatsTab(tabChats);
        BuildAnalyticsTab(tabAnalytics);
        BuildSettingsTab(tabSettings);

        var status = new StatusStrip();
        lblStatus = new ToolStripStatusLabel("Hazırdır");
        status.Items.Add(lblStatus);

        var pnlTop = new Panel { Dock = DockStyle.Top, Height = 64 };
        lblBusinessName = new Label
        {
            Text = "BELGIAN", AutoSize = true, Location = new Point(12, 4),
            Font = new Font(Font.FontFamily, 16, FontStyle.Bold)
        };
        lblBotStatus = new Label { Text = "Bot", AutoSize = true, Location = new Point(14, 38), Font = _bold };
        btnRefresh = new Button
        {
            Text = "⟳ Yenilə", Size = new Size(110, 36), Location = new Point(ClientSize.Width - 122, 14),
            Anchor = AnchorStyles.Top | AnchorStyles.Right
        };
        btnRefresh.Click += async (_, _) => await RefreshAsync(true);
        btnToggleBot = new Button
        {
            Text = "Botu deaktiv et", Size = new Size(160, 36), Location = new Point(ClientSize.Width - 292, 14),
            Anchor = AnchorStyles.Top | AnchorStyles.Right
        };
        btnToggleBot.Click += BtnToggleBot_Click;
        pnlTop.Controls.AddRange(new Control[] { lblBusinessName, lblBotStatus, btnToggleBot, btnRefresh });

        // Fill olan ən əvvəl, kənar panellər sonra əlavə olunur
        Controls.Add(tabMain);
        Controls.Add(status);
        Controls.Add(pnlTop);
        tabMain.BringToFront();

        ResumeLayout(true);
    }

    private static DataGridView NewGrid(params (string Header, float Weight)[] columns)
    {
        var g = new DataGridView
        {
            Dock = DockStyle.Fill,
            ReadOnly = true,
            AllowUserToAddRows = false,
            AllowUserToDeleteRows = false,
            AllowUserToResizeRows = false,
            MultiSelect = false,
            SelectionMode = DataGridViewSelectionMode.FullRowSelect,
            RowHeadersVisible = false,
            AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
            BackgroundColor = Color.White,
            BorderStyle = BorderStyle.None
        };
        foreach (var (header, weight) in columns)
        {
            g.Columns.Add(new DataGridViewTextBoxColumn
            {
                HeaderText = header, FillWeight = weight, SortMode = DataGridViewColumnSortMode.NotSortable
            });
        }
        return g;
    }

    private static Button Btn(string text, int x, int y, int w, int h, EventHandler click)
    {
        var b = new Button { Text = text, Location = new Point(x, y), Size = new Size(w, h) };
        b.Click += click;
        return b;
    }

    private static Label Lbl(string text, int x, int y) =>
        new() { Text = text, Location = new Point(x, y), AutoSize = true };

    private void BuildOrdersTab(TabPage tab)
    {
        dgvOrders = NewGrid(("№", 6), ("Tarix", 14), ("Müştəri (TG ID)", 14), ("Sifariş", 32),
                            ("Götürmə vaxtı", 12), ("Məbləğ (AZN)", 10), ("Status", 12));
        var pnl = new Panel { Dock = DockStyle.Bottom, Height = 52 };
        chkOnlyPending = new CheckBox { Text = "Yalnız gözləyənlər", Checked = true, AutoSize = true, Location = new Point(390, 17) };
        chkOnlyPending.CheckedChanged += (_, _) => RenderOrders();
        pnl.Controls.Add(Btn("✓ Tamamlandı (check)", 8, 9, 190, 34, BtnOrderComplete_Click));
        pnl.Controls.Add(Btn("✖ Sifarişi ləğv et", 206, 9, 160, 34, BtnOrderCancel_Click));
        pnl.Controls.Add(chkOnlyPending);
        tab.Controls.Add(dgvOrders);
        tab.Controls.Add(pnl);
        dgvOrders.BringToFront();
    }

    private void BuildReservationsTab(TabPage tab)
    {
        dgvReservations = NewGrid(("№", 6), ("Müştəri", 20), ("Telefon", 14), ("Tarix", 14),
                                  ("Saat", 10), ("Nəfər", 8), ("Status", 14));
        var pnl = new Panel { Dock = DockStyle.Bottom, Height = 52 };
        chkHideCancelled = new CheckBox { Text = "Ləğv olunanları gizlət", Checked = true, AutoSize = true, Location = new Point(224, 17) };
        chkHideCancelled.CheckedChanged += (_, _) => RenderReservations();
        pnl.Controls.Add(Btn("✖ Rezervasiyanı ləğv et", 8, 9, 200, 34, BtnReservationCancel_Click));
        pnl.Controls.Add(chkHideCancelled);
        tab.Controls.Add(dgvReservations);
        tab.Controls.Add(pnl);
        dgvReservations.BringToFront();
    }

    private void BuildMenuTab(TabPage tab)
    {
        dgvMenu = NewGrid(("Ad", 24), ("Kateqoriya", 16), ("Qiymət (AZN)", 10), ("Stok", 8), ("Təsvir / teqlər", 42));
        dgvMenu.SelectionChanged += (_, _) => { if (!_filling) LoadMenuEditor(); };

        var pnlTop = new Panel { Dock = DockStyle.Top, Height = 40 };
        txtMenuSearch = new TextBox { Location = new Point(62, 8), Width = 300 };
        txtMenuSearch.TextChanged += (_, _) => RenderMenu();
        pnlTop.Controls.Add(Lbl("Axtar:", 8, 12));
        pnlTop.Controls.Add(txtMenuSearch);

        var grp = new GroupBox { Text = "Məhsul məlumatı", Dock = DockStyle.Bottom, Height = 135 };
        txtMenuName = new TextBox { Location = new Point(110, 25), Width = 300 };
        numMenuPrice = new NumericUpDown
        {
            Location = new Point(530, 25), DecimalPlaces = 2, Maximum = 1000, Increment = 0.1m, Width = 100
        };
        txtMenuTags = new TextBox
        {
            Location = new Point(110, 59), Width = 700,
            Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        };
        grp.Controls.AddRange(new Control[]
        {
            Lbl("Ad", 10, 28), txtMenuName, Lbl("Qiymət (AZN)", 430, 28), numMenuPrice,
            Lbl("Təsvir / teqlər", 10, 62), txtMenuTags,
            Btn("+ Əlavə et", 10, 92, 110, 32, BtnMenuAdd_Click),
            Btn("Dəyiş (yadda saxla)", 130, 92, 150, 32, BtnMenuUpdate_Click),
            Btn("Sil", 290, 92, 90, 32, BtnMenuDelete_Click),
            Btn("Stok: var ↔ yoxdur", 390, 92, 150, 32, BtnMenuToggleStock_Click),
            Btn("Təmizlə", 550, 92, 90, 32, (_, _) => ClearMenuEditor())
        });

        tab.Controls.Add(dgvMenu);
        tab.Controls.Add(grp);
        tab.Controls.Add(pnlTop);
        dgvMenu.BringToFront();
    }

    private void BuildChatsTab(TabPage tab)
    {
        splitChats = new SplitContainer { Dock = DockStyle.Fill };
        dgvConversations = NewGrid(("Müştəri (TG ID)", 28), ("Rejim", 20), ("Mesaj", 10), ("Son mesaj", 42));
        dgvConversations.SelectionChanged += (_, _) => { if (!_filling) ShowSelectedChat(); };
        splitChats.Panel1.Controls.Add(dgvConversations);

        rtbChat = new RichTextBox { Dock = DockStyle.Fill, ReadOnly = true, BackColor = Color.White };
        lblChatInfo = new Label
        {
            Dock = DockStyle.Top, Height = 30, AutoSize = false, TextAlign = ContentAlignment.MiddleLeft,
            Font = _bold, Text = "Söhbət seçilməyib"
        };
        var pnl = new Panel { Dock = DockStyle.Bottom, Height = 52 };
        pnl.Controls.Add(Btn("Canlı adminə al", 8, 9, 160, 34, async (_, _) => await SetTakeoverAsync(true)));
        pnl.Controls.Add(Btn("Bota qaytar", 176, 9, 140, 34, async (_, _) => await SetTakeoverAsync(false)));
        splitChats.Panel2.Controls.Add(rtbChat);
        splitChats.Panel2.Controls.Add(lblChatInfo);
        splitChats.Panel2.Controls.Add(pnl);
        rtbChat.BringToFront();

        tab.Controls.Add(splitChats);
    }

    private void BuildAnalyticsTab(TabPage tab)
    {
        dgvTopics = NewGrid(("Mövzu", 60), ("Say", 15), ("Faiz", 15));
        lblSummary = new Label
        {
            Dock = DockStyle.Top, Height = 90, AutoSize = false, Font = new Font(Font.FontFamily, 11), Padding = new Padding(8)
        };
        tab.Controls.Add(dgvTopics);
        tab.Controls.Add(lblSummary);
        dgvTopics.BringToFront();
    }

    private TextBox AddRow(GroupBox g, string label, int row)
    {
        g.Controls.Add(Lbl(label, 10, 33 + row * 34));
        var t = new TextBox
        {
            Location = new Point(140, 30 + row * 34), Width = 400,
            Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        };
        g.Controls.Add(t);
        return t;
    }

    private void BuildSettingsTab(TabPage tab)
    {
        tab.AutoScroll = true;
        var grpPlace = new GroupBox { Text = "Məkan məlumatları", Location = new Point(12, 12), Size = new Size(560, 300) };
        var grpBot = new GroupBox { Text = "Bot davranışı (üslub və qaydalar)", Location = new Point(590, 12), Size = new Size(560, 300) };

        txtBizName = AddRow(grpPlace, "Ad", 0);
        txtBizAddress = AddRow(grpPlace, "Ünvan", 1);
        txtWorkingHours = AddRow(grpPlace, "İş saatları", 2);
        txtMenuUrl = AddRow(grpPlace, "Menyu linki", 3);
        txtLocationUrl = AddRow(grpPlace, "Lokasiya linki", 4);
        txtLatitude = AddRow(grpPlace, "Enlik (latitude)", 5);
        txtLongitude = AddRow(grpPlace, "Uzunluq (longitude)", 6);

        var hint = new Label
        {
            Location = new Point(10, 25), Size = new Size(540, 50), AutoSize = false,
            Text = "Botun üslubunu və qadağalarını yaz. Məs: \"Gənc və səmimi danış. Emoji işlətmə. " +
                   "Endirim haqqında söz vermə. Hər cavabı 2 cümləyə sığdır.\""
        };
        txtBotInstructions = new TextBox
        {
            Multiline = true, ScrollBars = ScrollBars.Vertical, Location = new Point(10, 80), Size = new Size(540, 210),
            Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right
        };
        grpBot.Controls.Add(hint);
        grpBot.Controls.Add(txtBotInstructions);

        tab.Controls.Add(grpPlace);
        tab.Controls.Add(grpBot);
        tab.Controls.Add(Btn("Yadda saxla", 12, 325, 160, 38, BtnSaveSettings_Click));
    }

    // =====================================================================
    //  Yeniləmə
    // =====================================================================
    private async Task RefreshAsync(bool manual)
    {
        if (manual) await _lock.WaitAsync();
        else if (!await _lock.WaitAsync(0)) return;

        try
        {
            _data = await _services.Dashboard.GetAsync();
            RenderAll();
            SetStatus($"Yeniləndi: {DateTime.Now:HH:mm:ss}");
        }
        catch (CafeApiException ex)
        {
            SetStatus("Xəta: " + ex.Message);
            if (manual) ShowError(ex.Message);
        }
        catch (Exception ex)
        {
            SetStatus("Xəta: " + ex.Message);
            if (manual) ShowError("Gözlənilməz xəta: " + ex.Message);
        }
        finally
        {
            _lock.Release();
        }
    }

    private async Task RunActionAsync(Func<Task> action, string successMessage)
    {
        try
        {
            await action();
            SetStatus(successMessage);
        }
        catch (CafeApiException ex)
        {
            ShowError(ex.Message);
            return;
        }
        await RefreshAsync(true);
        SetStatus(successMessage);
    }

    // =====================================================================
    //  Göstərmə
    // =====================================================================
    private void RenderAll()
    {
        if (_data is null) return;
        RenderHeader();
        TrackNewOrders();
        RenderOrders();
        RenderReservations();
        RenderMenu();
        RenderChats();
        RenderAnalytics();
        RenderSettingsOnce();
    }

    private void RenderHeader()
    {
        var b = _data!.Business;
        var name = string.IsNullOrWhiteSpace(b.Name) ? "Kafe" : b.Name;
        lblBusinessName.Text = name;
        Text = $"{name} - Admin Panel";
        lblBotStatus.Text = b.IsActive ? "Bot: aktiv" : "Bot: dayandırılıb";
        lblBotStatus.ForeColor = b.IsActive ? Color.SeaGreen : Color.Firebrick;
        btnToggleBot.Text = b.IsActive ? "Botu deaktiv et" : "Botu aktivləşdir";
    }

    private void TrackNewOrders()
    {
        var open = _data!.Orders.Where(o => o.IsOpen).Select(o => o.Id).ToHashSet();
        if (!_firstLoad && open.Any(id => !_seenOpenOrders.Contains(id))) SystemSounds.Asterisk.Play();
        _seenOpenOrders = open;
        _firstLoad = false;
    }

    private static string Money(decimal v) => v.ToString("0.00", CultureInfo.InvariantCulture);
    private static string When(DateTime? d) => d?.ToString("dd.MM.yyyy HH:mm") ?? "";

    private static Color? RowColor(bool cancelled, bool done)
    {
        if (cancelled) return Color.Gray;
        if (done) return Color.DarkGreen;
        return null;
    }

    private void RenderOrders()
    {
        if (_data is null) return;
        var items = _data.Orders
            .Where(o => !chkOnlyPending.Checked || o.IsOpen)
            .OrderByDescending(o => o.CreatedAt ?? DateTime.MinValue)
            .ToList();
        Fill(dgvOrders, items,
            (o, i) => new object?[]
            {
                i + 1, When(o.CreatedAt), o.CustomerTelegramId, o.ItemsSummary, o.PickupTime,
                Money(o.TotalPrice), StatusValues.ToDisplayText(o.Status)
            },
            o => RowColor(o.IsCancelled, o.IsCompleted));
    }

    private void RenderReservations()
    {
        if (_data is null) return;
        var items = _data.Reservations
            .Where(r => !chkHideCancelled.Checked || !r.IsCancelled)
            .OrderByDescending(r => r.CreatedAt ?? DateTime.MinValue)
            .ToList();
        Fill(dgvReservations, items,
            (r, i) => new object?[]
            {
                i + 1, r.CustomerName, r.CustomerPhone, r.ReservationDate, r.TimeShort, r.GuestCount,
                StatusValues.ToDisplayText(r.Status)
            },
            r => r.IsCancelled ? Color.Gray : null);
    }

    private void RenderMenu()
    {
        if (_data is null) return;
        var q = txtMenuSearch.Text.Trim();
        var items = _data.MenuItems
            .Where(m => q.Length == 0
                        || m.ItemName.Contains(q, StringComparison.OrdinalIgnoreCase)
                        || m.Category.Contains(q, StringComparison.OrdinalIgnoreCase))
            .OrderBy(m => m.Category).ThenBy(m => m.ItemName)
            .ToList();
        Fill(dgvMenu, items,
            (m, _) => new object?[] { m.ItemName, m.Category, Money(m.Price), m.StockText, m.IngredientsAndTags },
            m => m.InStock ? null : Color.Firebrick);
    }

    private void RenderChats()
    {
        if (_data is null) return;
        Fill(dgvConversations, _data.Conversations,
            (c, _) => new object?[]
            {
                c.CustomerTelegramId, c.IsHumanTakeover ? "Canlı admin" : "Bot", c.Messages.Count,
                c.LastMessage.Length > 90 ? c.LastMessage[..90] + "…" : c.LastMessage
            },
            c => c.IsHumanTakeover ? Color.DarkOrange : null);
        ShowSelectedChat();
    }

    private void RenderAnalytics()
    {
        var s = _services.Analytics.Build(_data!);
        lblSummary.Text =
            $"Sifarişlər: {s.TotalOrders} (gözləyən: {s.OpenOrders})   |   Rezervasiyalar: {s.TotalReservations} (aktiv: {s.ActiveReservations})\n" +
            $"Menyu: {s.MenuCount} məhsul (stokda yoxdur: {s.OutOfStock})\n" +
            $"Söhbətlər: {s.ConversationCount} (canlı admində: {s.HumanTakeovers})   |   Qeydə alınan suallar: {s.QuestionCount}";

        dgvTopics.Rows.Clear();
        foreach (var t in s.Topics)
            dgvTopics.Rows.Add(t.Topic, t.Count, t.Percent.ToString("0.#", CultureInfo.InvariantCulture) + " %");
    }

    private void RenderSettingsOnce()
    {
        if (_settingsLoaded || _data is null) return;
        var b = _data.Business;
        txtBizName.Text = b.Name;
        txtBizAddress.Text = b.Address;
        txtWorkingHours.Text = b.WorkingHours;
        txtMenuUrl.Text = b.MenuUrl;
        txtLocationUrl.Text = b.LocationUrl;
        txtLatitude.Text = b.Latitude?.ToString(CultureInfo.InvariantCulture) ?? "";
        txtLongitude.Text = b.Longitude?.ToString(CultureInfo.InvariantCulture) ?? "";
        txtBotInstructions.Text = b.StylePrompt;
        _settingsLoaded = true;
    }

    /// <summary>Cədvəli doldurur, seçimi və sürüşdürmə yerini qoruyur.</summary>
    private void Fill<T>(DataGridView g, IReadOnlyList<T> items, Func<T, int, object?[]> cells,
                         Func<T, Color?>? color = null) where T : Entity
    {
        _filling = true;
        try
        {
            var cur = g.CurrentRow;
            var selectedId = cur is { Selected: true } ? (cur.Tag as Entity)?.Id : null;
            var scroll = g.Rows.Count > 0 ? g.FirstDisplayedScrollingRowIndex : -1;

            g.SuspendLayout();
            g.Rows.Clear();
            for (var i = 0; i < items.Count; i++)
            {
                var idx = g.Rows.Add(cells(items[i], i));
                var row = g.Rows[idx];
                row.Tag = items[i];
                if (color?.Invoke(items[i]) is Color c) row.DefaultCellStyle.ForeColor = c;
            }

            var found = false;
            if (selectedId is not null)
            {
                foreach (DataGridViewRow r in g.Rows)
                {
                    if ((r.Tag as Entity)?.Id != selectedId) continue;
                    g.CurrentCell = r.Cells[0];
                    r.Selected = true;
                    found = true;
                    break;
                }
            }
            if (!found) g.ClearSelection();

            if (scroll >= 0 && scroll < g.Rows.Count)
            {
                try { g.FirstDisplayedScrollingRowIndex = scroll; } catch (InvalidOperationException) { }
            }
            g.ResumeLayout();
        }
        finally
        {
            _filling = false;
        }
    }

    private static bool TryGetSelected<T>(DataGridView g, out T item) where T : Entity
    {
        if (g.CurrentRow?.Tag is T t && g.CurrentRow.Selected) { item = t; return true; }
        item = null!;
        return false;
    }

    // =====================================================================
    //  Söhbət
    // =====================================================================
    private void ShowSelectedChat()
    {
        if (TryGetSelected<Conversation>(dgvConversations, out var c)) ShowChat(c);
        else ShowChat(null);
    }

    private void ShowChat(Conversation? c)
    {
        rtbChat.Clear();
        if (c is null) { lblChatInfo.Text = "Söhbət seçilməyib"; return; }

        lblChatInfo.Text = $"Müştəri: {c.CustomerTelegramId}   —   Rejim: {(c.IsHumanTakeover ? "Canlı admin" : "Bot")}";
        foreach (var m in c.Messages)
        {
            var user = m.Role == "user";
            rtbChat.SelectionStart = rtbChat.TextLength;
            rtbChat.SelectionLength = 0;
            rtbChat.SelectionColor = user ? Color.RoyalBlue : Color.SeaGreen;
            rtbChat.SelectionFont = _bold;
            rtbChat.AppendText(user ? "Müştəri: " : "Bot: ");
            rtbChat.SelectionColor = Color.Black;
            rtbChat.SelectionFont = rtbChat.Font;
            rtbChat.AppendText(m.Content + "\n\n");
        }
        rtbChat.SelectionStart = rtbChat.TextLength;
        rtbChat.ScrollToCaret();
    }

    private async Task SetTakeoverAsync(bool takeover)
    {
        if (!TryGetSelected<Conversation>(dgvConversations, out var c))
        { ShowInfo("Əvvəlcə söhbəti seç."); return; }

        await RunActionAsync(() => _services.Conversations.SetTakeoverAsync(c.Id, takeover),
            takeover ? "Söhbət canlı adminə alındı (bot susdurulub)." : "Söhbət yenidən bota qaytarıldı.");
    }

    // =====================================================================
    //  Düymələr
    // =====================================================================
    private async void BtnToggleBot_Click(object? sender, EventArgs e)
    {
        if (_data is null) return;
        var turnOn = !_data.Business.IsActive;
        if (!turnOn && !Confirm("Bot dayandırılsın? Müştərilərə cavab verilməyəcək.")) return;

        await RunActionAsync(() => _services.Business.SetBotActiveAsync(turnOn),
            turnOn ? "Bot aktivləşdirildi." : "Bot dayandırıldı.");
    }

    private async void BtnOrderComplete_Click(object? sender, EventArgs e)
    {
        if (!TryGetSelected<TakeawayOrder>(dgvOrders, out var order))
        { ShowInfo("Əvvəlcə cədvəldən sifarişi seç."); return; }
        if (order.IsCompleted) { ShowInfo("Bu sifariş artıq tamamlanıb."); return; }

        await RunActionAsync(() => _services.Orders.MarkCompletedAsync(order.Id), "Sifariş tamamlandı.");
    }

    private async void BtnOrderCancel_Click(object? sender, EventArgs e)
    {
        if (!TryGetSelected<TakeawayOrder>(dgvOrders, out var order))
        { ShowInfo("Əvvəlcə cədvəldən sifarişi seç."); return; }
        if (!Confirm($"Bu sifariş ləğv edilsin?\n\n{order.ItemsSummary}")) return;

        await RunActionAsync(() => _services.Orders.CancelAsync(order.Id), "Sifariş ləğv edildi.");
    }

    private async void BtnReservationCancel_Click(object? sender, EventArgs e)
    {
        if (!TryGetSelected<Reservation>(dgvReservations, out var res))
        { ShowInfo("Əvvəlcə cədvəldən rezervasiyanı seç."); return; }
        if (res.IsCancelled) { ShowInfo("Bu rezervasiya artıq ləğv olunub."); return; }
        if (!Confirm($"{res.CustomerName} - {res.ReservationDate} {res.TimeShort} rezervasiyası ləğv edilsin?")) return;

        await RunActionAsync(() => _services.Reservations.CancelAsync(res.Id), "Rezervasiya ləğv edildi.");
    }

    private void LoadMenuEditor()
    {
        if (!TryGetSelected<MenuItem>(dgvMenu, out var item)) return;
        txtMenuName.Text = item.ItemName;
        numMenuPrice.Value = Math.Clamp(item.Price, numMenuPrice.Minimum, numMenuPrice.Maximum);
        txtMenuTags.Text = item.IngredientsAndTags;
    }

    private void ClearMenuEditor()
    {
        txtMenuName.Clear();
        txtMenuTags.Clear();
        numMenuPrice.Value = 0;
        dgvMenu.ClearSelection();
    }

    private async void BtnMenuAdd_Click(object? sender, EventArgs e)
    {
        var name = txtMenuName.Text.Trim();
        if (name.Length == 0) { ShowInfo("Məhsulun adını yaz."); return; }
        var price = numMenuPrice.Value;
        var tags = txtMenuTags.Text.Trim();

        await RunActionAsync(() => _services.Menu.AddAsync(name, price, tags), $"'{name}' menyuya əlavə edildi.");
        ClearMenuEditor();
    }

    private async void BtnMenuUpdate_Click(object? sender, EventArgs e)
    {
        if (!TryGetSelected<MenuItem>(dgvMenu, out var item))
        { ShowInfo("Dəyişmək üçün cədvəldən məhsulu seç."); return; }
        var name = txtMenuName.Text.Trim();
        if (name.Length == 0) { ShowInfo("Məhsulun adı boş ola bilməz."); return; }

        var request = new MenuUpdateRequest
        {
            ItemName = name,
            Price = numMenuPrice.Value,
            IngredientsAndTags = txtMenuTags.Text.Trim()
        };
        await RunActionAsync(() => _services.Menu.UpdateAsync(item.Id, request), $"'{name}' yeniləndi.");
    }

    private async void BtnMenuDelete_Click(object? sender, EventArgs e)
    {
        if (!TryGetSelected<MenuItem>(dgvMenu, out var item))
        { ShowInfo("Silmək üçün cədvəldən məhsulu seç."); return; }
        if (!Confirm($"'{item.ItemName}' menyudan silinsin?")) return;

        await RunActionAsync(() => _services.Menu.DeleteAsync(item.Id), $"'{item.ItemName}' silindi.");
        ClearMenuEditor();
    }

    private async void BtnMenuToggleStock_Click(object? sender, EventArgs e)
    {
        if (!TryGetSelected<MenuItem>(dgvMenu, out var item))
        { ShowInfo("Əvvəlcə cədvəldən məhsulu seç."); return; }
        var newState = !item.InStock;

        await RunActionAsync(() => _services.Menu.SetAvailabilityAsync(item.Id, newState),
            newState ? $"'{item.ItemName}' stokda var." : $"'{item.ItemName}' stokda yoxdur.");
    }

    private async void BtnSaveSettings_Click(object? sender, EventArgs e)
    {
        var name = txtBizName.Text.Trim();
        if (name.Length == 0) { ShowInfo("Məkanın adı boş ola bilməz."); return; }
        if (!TryParseOptionalDouble(txtLatitude.Text, out var lat) ||
            !TryParseOptionalDouble(txtLongitude.Text, out var lon))
        { ShowInfo("Enlik/uzunluq rəqəm olmalıdır, məsələn: 40.4093"); return; }

        var request = new BusinessUpdateRequest
        {
            Name = name,
            Address = txtBizAddress.Text.Trim(),
            WorkingHours = txtWorkingHours.Text.Trim(),
            MenuUrl = txtMenuUrl.Text.Trim(),
            LocationUrl = txtLocationUrl.Text.Trim(),
            Latitude = lat,
            Longitude = lon,
            BotInstructions = txtBotInstructions.Text.Trim()
        };

        await RunActionAsync(async () =>
        {
            await _services.Business.UpdateAsync(request);
            _settingsLoaded = false; // saxlandıqdan sonra formu bazadan yenidən doldur
        }, "Ayarlar yadda saxlandı. Bot yeni təlimatla işləyəcək.");
    }

    private static bool TryParseOptionalDouble(string text, out double? value)
    {
        value = null;
        text = text.Trim().Replace(',', '.');
        if (text.Length == 0) return true;
        if (!double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out var d)) return false;
        value = d;
        return true;
    }

    // =====================================================================
    //  Köməkçilər
    // =====================================================================
    private void SetStatus(string text) => lblStatus.Text = text;

    private static void ShowInfo(string text) =>
        MessageBox.Show(text, "Məlumat", MessageBoxButtons.OK, MessageBoxIcon.Information);

    private static void ShowError(string text) =>
        MessageBox.Show(text, "Xəta", MessageBoxButtons.OK, MessageBoxIcon.Error);

    private static bool Confirm(string text) =>
        MessageBox.Show(text, "Təsdiq", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes;
}
