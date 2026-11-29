import Constants from 'expo-constants';

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || Constants.expoConfig?.extra?.apiUrl || '').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

let authToken = null;
let onUnauthorized = null;

export function setToken(token) {
  authToken = token;
}

export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

async function request(path, { method = 'GET', body } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  let res;
  try {
    res = await fetch(API_URL + path, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (e) {
    throw new ApiError('Нет связи с сервером. Проверьте интернет.', 0);
  } finally {
    clearTimeout(timer);
  }
  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }
  if (!res.ok) {
    if (res.status === 401 && authToken && onUnauthorized) onUnauthorized();
    throw new ApiError((data && data.detail) || 'Ошибка сервера, попробуйте позже', res.status);
  }
  return data;
}

export const Api = {
  register: (data) => request('/auth/register', { method: 'POST', body: data }),
  login: (email, password) => request('/auth/login', { method: 'POST', body: { email, password } }),
  me: () => request('/me'),
  deleteMe: () => request('/me', { method: 'DELETE' }),
  savePushToken: (token) => request('/me/push-token', { method: 'POST', body: { token } }),

  listings: (favoritesOnly = false) => request(`/listings${favoritesOnly ? '?favorites=1' : ''}`),
  listing: (id) => request(`/listings/${id}`),
  book: (listingId, quantity) => request('/bookings', { method: 'POST', body: { listing_id: listingId, quantity } }),
  myBookings: () => request('/bookings'),
  cancelBooking: (id) => request(`/bookings/${id}/cancel`, { method: 'POST' }),

  favorites: () => request('/favorites'),
  addFavorite: (venueId) => request(`/favorites/${venueId}`, { method: 'PUT' }),
  removeFavorite: (venueId) => request(`/favorites/${venueId}`, { method: 'DELETE' }),

  myVenues: () => request('/partner/venues'),
  createVenue: (data) => request('/partner/venues', { method: 'POST', body: data }),
  updateVenue: (id, data) => request(`/partner/venues/${id}`, { method: 'PUT', body: data }),
  myListings: () => request('/partner/listings'),
  createListing: (data) => request('/partner/listings', { method: 'POST', body: data }),
  closeListing: (id) => request(`/partner/listings/${id}/close`, { method: 'POST' }),
  partnerBookings: (status) => request(`/partner/bookings${status ? `?status=${status}` : ''}`),
  redeem: (code) => request('/partner/redeem', { method: 'POST', body: { code } }),

  adminVenues: (status = 'pending') => request(`/admin/venues?status=${status}`),
  approveVenue: (id) => request(`/admin/venues/${id}/approve`, { method: 'POST' }),
  rejectVenue: (id) => request(`/admin/venues/${id}/reject`, { method: 'POST' }),
};
