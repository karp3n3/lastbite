import React from 'react';
import { FlatList, RefreshControl, Text, View } from 'react-native';

import { Api } from '../../api';
import { money, pickupWindow, STATUS } from '../../format';
import { colors, space } from '../../theme';
import { Badge, Button, Card, Empty, ErrorBox, Loading, styles, useLoader } from '../../ui';

export default function BookingsScreen({ navigation }) {
  const list = useLoader(() => Api.myBookings());
  if (list.loading) return <Loading />;

  const data = [...(list.data || [])].sort((a, b) => (a.status === 'active') === (b.status === 'active') ? 0 : a.status === 'active' ? -1 : 1);

  return (
    <FlatList
      style={styles.screen}
      contentContainerStyle={styles.listContent}
      data={data}
      keyExtractor={(i) => String(i.id)}
      refreshControl={<RefreshControl refreshing={list.refreshing} onRefresh={list.refresh} tintColor={colors.primary} />}
      ListHeaderComponent={<ErrorBox message={list.error} onRetry={list.reload} />}
      ListEmptyComponent={
        list.data ? (
          <Empty
            title="Броней пока нет"
            text="Выберите бокс на витрине — код для получения появится здесь."
            action={<Button title="На витрину" onPress={() => navigation.navigate('Feed')} />}
          />
        ) : null
      }
      renderItem={({ item }) => {
        const st = STATUS[item.status] || STATUS.active;
        const active = item.status === 'active';
        return (
          <Card onPress={() => navigation.navigate('Booking', { booking: item })} style={!active && { opacity: 0.75 }}>
            <View style={styles.between}>
              <Text style={[styles.h2, { flex: 1 }]} numberOfLines={1}>
                {item.listing.title}
              </Text>
              <Badge label={st.label} tone={st.tone} />
            </View>
            <Text style={[styles.muted, { marginTop: space(1) }]}>{item.venue.name}</Text>
            <Text style={[styles.muted, { marginTop: space(1) }]}>{pickupWindow(item.listing.pickup_start, item.listing.pickup_end)}</Text>
            <View style={[styles.between, { marginTop: space(3) }]}>
              {active ? (
                <Text style={{ fontSize: 22, fontWeight: '800', letterSpacing: 3, color: colors.primary }}>{item.code}</Text>
              ) : (
                <View />
              )}
              <Text style={{ fontWeight: '700', color: colors.text }}>
                {item.quantity} × · {money(item.total_price)}
              </Text>
            </View>
          </Card>
        );
      }}
    />
  );
}
