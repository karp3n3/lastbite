import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Alert, FlatList, Pressable, RefreshControl, Text, View } from 'react-native';

import { Api } from '../../api';
import { colors, space } from '../../theme';
import { Card, Empty, ErrorBox, Loading, styles, useLoader } from '../../ui';

export default function FavoritesScreen() {
  const list = useLoader(() => Api.favorites());
  if (list.loading) return <Loading />;

  async function remove(venue) {
    try {
      await Api.removeFavorite(venue.id);
      list.setData((list.data || []).filter((v) => v.id !== venue.id));
    } catch (e) {
      Alert.alert('Не получилось', e.message);
    }
  }

  return (
    <FlatList
      style={styles.screen}
      contentContainerStyle={styles.listContent}
      data={list.data || []}
      keyExtractor={(i) => String(i.id)}
      refreshControl={<RefreshControl refreshing={list.refreshing} onRefresh={list.refresh} tintColor={colors.primary} />}
      ListHeaderComponent={
        <View>
          <ErrorBox message={list.error} onRetry={list.reload} />
          {list.data && list.data.length > 0 ? (
            <Text style={[styles.muted, { marginBottom: space(3) }]}>Пришлём уведомление, когда здесь появятся новые боксы.</Text>
          ) : null}
        </View>
      }
      ListEmptyComponent={
        list.data ? <Empty title="Нет избранных заведений" text="Нажмите ♡ на странице бокса, чтобы следить за заведением." /> : null
      }
      renderItem={({ item }) => (
        <Card>
          <View style={styles.between}>
            <View style={{ flex: 1, paddingRight: space(3) }}>
              <Text style={styles.h2}>{item.name}</Text>
              <Text style={[styles.muted, { marginTop: space(1) }]}>{item.address}</Text>
            </View>
            <Pressable onPress={() => remove(item)} hitSlop={12} accessibilityLabel="Убрать из избранного">
              <Ionicons name="heart" size={26} color={colors.accent} />
            </Pressable>
          </View>
        </Card>
      )}
    />
  );
}
