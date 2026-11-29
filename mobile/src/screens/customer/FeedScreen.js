import React, { useState } from 'react';
import { FlatList, RefreshControl, Text, View } from 'react-native';

import { Api } from '../../api';
import { money, pickupWindow } from '../../format';
import { colors, space } from '../../theme';
import { Badge, Card, Chips, Empty, ErrorBox, Loading, styles, useLoader } from '../../ui';

export function ListingCard({ item, onPress }) {
  const few = item.quantity_left <= 2;
  return (
    <Card onPress={onPress}>
      <View style={styles.between}>
        <Text style={[styles.muted, { flex: 1 }]} numberOfLines={1}>
          {item.venue?.name}
        </Text>
        <Badge label={`−${item.discount_percent}%`} tone="accent" />
      </View>
      <Text style={[styles.h2, { marginTop: space(1.5) }]}>{item.title}</Text>
      <Text style={[styles.muted, { marginTop: space(1) }]}>Забрать: {pickupWindow(item.pickup_start, item.pickup_end)}</Text>
      <View style={[styles.between, { marginTop: space(3) }]}>
        <View style={styles.row}>
          <Text style={{ fontSize: 20, fontWeight: '800', color: colors.primary }}>{money(item.price)}</Text>
          <Text style={{ marginLeft: space(2), color: colors.muted, textDecorationLine: 'line-through' }}>{money(item.original_price)}</Text>
        </View>
        <Text style={{ color: few ? colors.accent : colors.muted, fontWeight: few ? '700' : '500' }}>
          {few ? `Осталось ${item.quantity_left}` : `${item.quantity_left} шт.`}
        </Text>
      </View>
    </Card>
  );
}

export default function FeedScreen({ navigation }) {
  const [onlyFavorites, setOnlyFavorites] = useState(false);
  const feed = useLoader(() => Api.listings(onlyFavorites));

  function switchFilter(v) {
    setOnlyFavorites(v);
    feed.setData(null);
    Api.listings(v).then(feed.setData).catch(() => feed.reload());
  }

  if (feed.loading) return <Loading />;

  return (
    <FlatList
      style={styles.screen}
      contentContainerStyle={styles.listContent}
      data={feed.data || []}
      keyExtractor={(i) => String(i.id)}
      refreshControl={<RefreshControl refreshing={feed.refreshing} onRefresh={feed.refresh} tintColor={colors.primary} />}
      ListHeaderComponent={
        <View>
          <Chips
            value={onlyFavorites}
            onChange={switchFilter}
            options={[
              { value: false, label: 'Все боксы' },
              { value: true, label: 'Избранные заведения' },
            ]}
          />
          <ErrorBox message={feed.error} onRetry={feed.reload} />
        </View>
      }
      ListEmptyComponent={
        feed.data ? (
          <Empty
            title={onlyFavorites ? 'Пока пусто' : 'Сейчас боксов нет'}
            text={
              onlyFavorites
                ? 'Добавьте заведения в избранное — мы пришлём уведомление, когда у них появятся боксы.'
                : 'Заведения обычно выкладывают боксы ближе к вечеру. Потяните вниз, чтобы обновить.'
            }
          />
        ) : null
      }
      renderItem={({ item }) => <ListingCard item={item} onPress={() => navigation.navigate('Listing', { id: item.id })} />}
    />
  );
}
