import React from 'react';
import { Alert, FlatList, RefreshControl, Text, View } from 'react-native';

import { Api } from '../api';
import { colors, space } from '../theme';
import { Button, Card, Empty, ErrorBox, Loading, styles, useLoader } from '../ui';

export default function AdminScreen() {
  const list = useLoader(() => Api.adminVenues('pending'));
  if (list.loading) return <Loading />;

  async function act(venue, approve) {
    try {
      if (approve) await Api.approveVenue(venue.id);
      else await Api.rejectVenue(venue.id);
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
      ListHeaderComponent={<ErrorBox message={list.error} onRetry={list.reload} />}
      ListEmptyComponent={list.data ? <Empty title="Заявок нет" text="Новые заведения появятся здесь." /> : null}
      renderItem={({ item }) => (
        <Card>
          <Text style={styles.h2}>{item.name}</Text>
          <Text style={[styles.muted, { marginTop: space(1) }]}>{item.address}</Text>
          {item.phone ? <Text style={[styles.muted, { marginTop: space(1) }]}>{item.phone}</Text> : null}
          <Text style={[styles.muted, { marginTop: space(1) }]}>Владелец: {item.owner_email}</Text>
          {item.description ? <Text style={[styles.body, { marginTop: space(2) }]}>{item.description}</Text> : null}
          <View style={{ flexDirection: 'row', gap: space(3), marginTop: space(4) }}>
            <Button title="Одобрить" small style={{ flex: 1 }} onPress={() => act(item, true)} />
            <Button title="Отклонить" small variant="danger" style={{ flex: 1 }} onPress={() => act(item, false)} />
          </View>
        </Card>
      )}
    />
  );
}
