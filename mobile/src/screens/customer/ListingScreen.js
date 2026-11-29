import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Alert, Pressable, ScrollView, Text, View } from 'react-native';

import { Api } from '../../api';
import { money, pickupWindow } from '../../format';
import { colors, space } from '../../theme';
import { Badge, Button, Card, ErrorBox, Loading, styles, useLoader } from '../../ui';

const MAX_PER_BOOKING = 5;

export default function ListingScreen({ route, navigation }) {
  const { id } = route.params;
  const listing = useLoader(() => Api.listing(id));
  const [qty, setQty] = useState(1);
  const [busy, setBusy] = useState(false);
  const [favBusy, setFavBusy] = useState(false);

  if (listing.loading) return <Loading />;
  const item = listing.data;
  if (!item) return <ErrorBox message={listing.error} onRetry={listing.reload} />;

  const max = Math.min(MAX_PER_BOOKING, item.quantity_left);
  const closed = !item.active || item.quantity_left === 0 || new Date(item.pickup_end) <= new Date();

  async function toggleFavorite() {
    setFavBusy(true);
    try {
      const res = item.is_favorite ? await Api.removeFavorite(item.venue_id) : await Api.addFavorite(item.venue_id);
      listing.setData({ ...item, is_favorite: res.is_favorite });
    } catch (e) {
      Alert.alert('Не получилось', e.message);
    } finally {
      setFavBusy(false);
    }
  }

  async function book() {
    setBusy(true);
    try {
      const booking = await Api.book(item.id, qty);
      navigation.replace('Booking', { booking });
    } catch (e) {
      Alert.alert('Бронь не оформлена', e.message);
      listing.reload();
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.formContent}>
      <View style={styles.between}>
        <Text style={[styles.muted, { flex: 1 }]}>{item.venue?.name}</Text>
        <Pressable onPress={toggleFavorite} disabled={favBusy} hitSlop={12} accessibilityLabel="Избранное">
          <Ionicons name={item.is_favorite ? 'heart' : 'heart-outline'} size={28} color={item.is_favorite ? colors.accent : colors.muted} />
        </Pressable>
      </View>
      <Text style={[styles.h1, { marginTop: space(2) }]}>{item.title}</Text>
      {item.description ? <Text style={[styles.body, { marginTop: space(3) }]}>{item.description}</Text> : null}

      <Card style={{ marginTop: space(5) }}>
        <View style={styles.row}>
          <Ionicons name="time-outline" size={20} color={colors.primary} />
          <Text style={[styles.body, { marginLeft: space(2), fontWeight: '600' }]}>{pickupWindow(item.pickup_start, item.pickup_end)}</Text>
        </View>
        <View style={[styles.row, { marginTop: space(3), alignItems: 'flex-start' }]}>
          <Ionicons name="location-outline" size={20} color={colors.primary} />
          <Text style={[styles.body, { marginLeft: space(2), flex: 1 }]}>{item.venue?.address}</Text>
        </View>
      </Card>

      <Card>
        <View style={styles.between}>
          <View>
            <Text style={{ fontSize: 26, fontWeight: '800', color: colors.primary }}>{money(item.price)}</Text>
            <Text style={{ color: colors.muted, textDecorationLine: 'line-through' }}>{money(item.original_price)}</Text>
          </View>
          <Badge label={`Скидка ${item.discount_percent}%`} tone="accent" />
        </View>
        <Text style={[styles.muted, { marginTop: space(3) }]}>
          Что именно будет в боксе, решает заведение — это то, что осталось к концу дня. Оплата при получении.
        </Text>
      </Card>

      {item.my_booking_id ? (
        <Button title="У вас уже есть бронь — открыть" variant="secondary" onPress={() => navigation.navigate('Tabs', { screen: 'Bookings' })} />
      ) : closed ? (
        <Button title="Бронирование закрыто" disabled onPress={() => {}} />
      ) : (
        <>
          <View style={[styles.between, { marginBottom: space(4) }]}>
            <Text style={styles.h2}>Количество</Text>
            <View style={styles.row}>
              <Stepper icon="remove" disabled={qty <= 1} onPress={() => setQty(qty - 1)} />
              <Text style={{ fontSize: 20, fontWeight: '700', width: 44, textAlign: 'center' }}>{qty}</Text>
              <Stepper icon="add" disabled={qty >= max} onPress={() => setQty(qty + 1)} />
            </View>
          </View>
          <Button title={`Забронировать · ${money(item.price * qty)}`} onPress={book} loading={busy} />
          <Text style={[styles.muted, { textAlign: 'center', marginTop: space(2) }]}>Осталось {item.quantity_left} шт.</Text>
        </>
      )}
    </ScrollView>
  );
}

function Stepper({ icon, onPress, disabled }) {
  return (
    <Pressable
      onPress={disabled ? undefined : onPress}
      style={{
        width: 40,
        height: 40,
        borderRadius: 20,
        borderWidth: 1,
        borderColor: colors.border,
        backgroundColor: colors.card,
        alignItems: 'center',
        justifyContent: 'center',
        opacity: disabled ? 0.4 : 1,
      }}
    >
      <Ionicons name={icon} size={20} color={colors.primary} />
    </Pressable>
  );
}
