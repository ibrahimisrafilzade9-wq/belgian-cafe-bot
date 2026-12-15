using CafeAdmin.Data.Contracts;
using CafeAdmin.Data.Infrastructure;
using CafeAdmin.Data.Models;
using CafeAdmin.Data.Requests;

namespace CafeAdmin.Data.Services;

public sealed class DashboardService : IDashboardService
{
    private readonly ApiClient _api;
    public DashboardService(ApiClient api) => _api = api;

    public async Task<DashboardData> GetAsync()
    {
        var json = await _api.GetAsync($"api/dashboard/{Uri.EscapeDataString(_api.BusinessId)}");
        try { return Parsers.Dashboard(json); }
        catch (Exception ex) when (ex is not CafeApiException)
        {
            throw new CafeApiException("Backend cavabını oxumaq mümkün olmadı: " + ex.Message, ex);
        }
    }
}

public sealed class BusinessService : IBusinessService
{
    private readonly ApiClient _api;
    public BusinessService(ApiClient api) => _api = api;

    private Task Patch(Dictionary<string, object?> body) =>
        _api.PatchAsync($"api/business/{Uri.EscapeDataString(_api.BusinessId)}", body);

    public Task SetBotActiveAsync(bool active) =>
        Patch(new() { ["is_bot_active"] = active });

    public Task UpdateAsync(BusinessUpdateRequest r)
    {
        var body = new Dictionary<string, object?>();
        if (r.Name is not null) body["name"] = r.Name;
        if (r.Address is not null) body["address"] = r.Address;
        if (r.WorkingHours is not null) body["working_hours"] = r.WorkingHours;
        if (r.MenuUrl is not null) body["menu_url"] = r.MenuUrl;
        if (r.LocationUrl is not null) body["location_url"] = r.LocationUrl;
        if (r.Latitude is not null) body["latitude"] = r.Latitude;
        if (r.Longitude is not null) body["longitude"] = r.Longitude;
        if (r.BotInstructions is not null) body["custom_style_prompt"] = r.BotInstructions;
        if (r.IsActive is not null) body["is_bot_active"] = r.IsActive;
        return Patch(body);
    }
}

public sealed class OrderService : IOrderService
{
    private readonly ApiClient _api;
    public OrderService(ApiClient api) => _api = api;

    private Task SetStatus(string id, string status) =>
        _api.PatchAsync($"api/orders/{Uri.EscapeDataString(id)}/status", new { status });

    public Task MarkCompletedAsync(string orderId) => SetStatus(orderId, StatusValues.Completed);
    public Task CancelAsync(string orderId) => SetStatus(orderId, StatusValues.Cancelled);
}

public sealed class ReservationService : IReservationService
{
    private readonly ApiClient _api;
    public ReservationService(ApiClient api) => _api = api;

    public Task CancelAsync(string reservationId) =>
        _api.PatchAsync($"api/reservations/{Uri.EscapeDataString(reservationId)}/status",
            new { status = StatusValues.Cancelled });
}

public sealed class MenuService : IMenuService
{
    private readonly ApiClient _api;
    public MenuService(ApiClient api) => _api = api;

    public Task AddAsync(string name, decimal price, string tags) =>
        _api.PostAsync("api/menu", new Dictionary<string, object?>
        {
            ["business_id"] = _api.BusinessId,
            ["item_name"] = name,
            ["price"] = price,
            ["ingredients_and_tags"] = tags,
            ["is_available"] = true
        });

    public Task UpdateAsync(string itemId, MenuUpdateRequest r)
    {
        var body = new Dictionary<string, object?>();
        if (r.ItemName is not null) body["item_name"] = r.ItemName;
        if (r.Price is not null) body["price"] = r.Price;
        if (r.IngredientsAndTags is not null) body["ingredients_and_tags"] = r.IngredientsAndTags;
        if (r.InStock is not null) body["is_available"] = r.InStock;
        return _api.PatchAsync($"api/menu/{Uri.EscapeDataString(itemId)}", body);
    }

    public Task DeleteAsync(string itemId) =>
        _api.DeleteAsync($"api/menu/{Uri.EscapeDataString(itemId)}");

    public Task SetAvailabilityAsync(string itemId, bool inStock) =>
        UpdateAsync(itemId, new MenuUpdateRequest { InStock = inStock });
}

public sealed class ConversationService : IConversationService
{
    private readonly ApiClient _api;
    public ConversationService(ApiClient api) => _api = api;

    public Task SetTakeoverAsync(string conversationId, bool takeover) =>
        _api.PatchAsync($"api/conversations/{Uri.EscapeDataString(conversationId)}/takeover",
            new { is_human_takeover = takeover });
}

public sealed class AnalyticsService : IAnalyticsService
{
    public AnalyticsSummary Build(DashboardData d)
    {
        var topics = d.QuestionLogs
            .Where(q => !string.IsNullOrWhiteSpace(q.Topic))
            .GroupBy(q => q.Topic.Trim(), StringComparer.OrdinalIgnoreCase)
            .Select(g => new TopicStat { Topic = g.Key, Count = g.Count() })
            .OrderByDescending(t => t.Count)
            .ToList();
        var total = topics.Sum(t => t.Count);
        foreach (var t in topics) t.Percent = total == 0 ? 0 : t.Count * 100.0 / total;

        return new AnalyticsSummary
        {
            TotalOrders = d.Orders.Count,
            OpenOrders = d.Orders.Count(o => o.IsOpen),
            TotalReservations = d.Reservations.Count,
            ActiveReservations = d.Reservations.Count(r => !r.IsCancelled),
            MenuCount = d.MenuItems.Count,
            OutOfStock = d.MenuItems.Count(m => !m.InStock),
            ConversationCount = d.Conversations.Count,
            HumanTakeovers = d.Conversations.Count(c => c.IsHumanTakeover),
            QuestionCount = d.QuestionLogs.Count,
            Topics = topics
        };
    }
}

/// <summary>UI yalnız bu sinfi tanıyır.</summary>
public sealed class CafeAdminServices : IDisposable
{
    private readonly ApiClient _api;

    public IDashboardService Dashboard { get; }
    public IBusinessService Business { get; }
    public IOrderService Orders { get; }
    public IReservationService Reservations { get; }
    public IMenuService Menu { get; }
    public IConversationService Conversations { get; }
    public IAnalyticsService Analytics { get; }

    public CafeAdminServices(ApiSettings settings)
    {
        _api = new ApiClient(settings);
        Dashboard = new DashboardService(_api);
        Business = new BusinessService(_api);
        Orders = new OrderService(_api);
        Reservations = new ReservationService(_api);
        Menu = new MenuService(_api);
        Conversations = new ConversationService(_api);
        Analytics = new AnalyticsService();
    }

    public void Dispose() => _api.Dispose();
}
