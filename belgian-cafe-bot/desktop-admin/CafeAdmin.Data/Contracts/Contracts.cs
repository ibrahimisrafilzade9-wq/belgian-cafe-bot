using CafeAdmin.Data.Models;
using CafeAdmin.Data.Requests;

namespace CafeAdmin.Data.Contracts;

public interface IDashboardService
{
    Task<DashboardData> GetAsync();
}

public interface IBusinessService
{
    Task SetBotActiveAsync(bool active);
    Task UpdateAsync(BusinessUpdateRequest request);
}

public interface IOrderService
{
    Task MarkCompletedAsync(string orderId);
    Task CancelAsync(string orderId);
}

public interface IReservationService
{
    Task CancelAsync(string reservationId);
}

public interface IMenuService
{
    Task AddAsync(string name, decimal price, string tags);
    Task UpdateAsync(string itemId, MenuUpdateRequest request);
    Task DeleteAsync(string itemId);
    Task SetAvailabilityAsync(string itemId, bool inStock);
}

public interface IConversationService
{
    Task SetTakeoverAsync(string conversationId, bool takeover);
}

public interface IAnalyticsService
{
    AnalyticsSummary Build(DashboardData data);
}
