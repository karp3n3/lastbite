import React from 'react';
import { Alert, RefreshControl, ScrollView, Text, View } from 'react-native';

import { Api } from '../../api';
import { money, pickupWindow, VENUE_STATUS } from '../../format';
import { colors, space } from '../../theme';
import { Badge, Button, Card, Empty, ErrorBox, Loading, styles, useLoader } from '../../ui';

export default function PartnerHomeScreen({ navigation }) {
  const data = useLoader(async () => {
    const [venues, listings] = await Promise.all([Api.myVenues(), Api.myListings()]);
    return { venues, listings };
  });

  if (data.loading) return <Loading />;
  const venues = data.data?.venues || [];
  const listings = data.data?.listings || [];
  const current = listings.filter((l) => l.active && !l.expired);
  const past = listings.filter((l) => !l.active || l.expired).slice(0, 20);

  function close(listing) {
    Alert.alert(
      'Снять бокс с продажи?',
      'Новые брони приниматься не будут. Уже оформленные брони нужно выдать.',
      [
        { text: 'Нет', style: 'cancel' },
        {
          text: 'Снять',
          style: 'destructive',
          onPress: async () => {
            try {
              await Api.closeListing(listing.id);
              data.reload();
            } catch (e) {
              Alert.alert('Не получилось', e.message);
            }
          },
        },
      ],
    );
  }

  if (!data.error && venues.length === 0) {
    return (
      <ScrollView style={styles.screen} contentContainerStyle={styles.listContent}>
        <Empty
          title="Добавьте заведение"
          text="Укажите название и адрес — после этого можно выкладывать боксы."
          action={<Button title="Добавить заведение" onPress={() => navigation.navigate('VenueForm')} />}
        />
      </ScrollView>
    );
  }

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.listContent}
      refreshControl={<RefreshControl refreshing={data.refreshing} onRefresh={data.refresh} tintColor={colors.primary} />}
    >
      <ErrorBox message={data.error} onRetry={data.reload} />

      {venues.map((v) => {
        const st = VENUE_STATUS[v.status] || VENUE_STATUS.pending;
        return (
          <Card key={v.id} onPress={() => navigation.navigate('VenueForm', { venue: v })}>
            <View style={styles.between}>
              <Text style={[styles.h2, { flex: 1 }]}>{v.name}</Text>
              <Badge label={st.label} tone={st.tone} />
            </View>
            <Text style={[styles.muted, { marginTop: space(1) }]}>{v.address}</Text>
            {v.status === 'pending' ? (
              <Text style={[styles.muted, { marginTop: space(2), color: colors.accent }]}>
                Боксы станут видны покупателям после проверки заведения.
              </Text>
            ) : null}
          </Card>
        );
      })}

      <Button
        title="+ Новый бокс"
        onPress={() => navigation.navigate('ListingForm', { venues })}
        disabled={!venues.some((v) => v.status !== 'rejected')}
        style={{ marginVertical: space(3) }}
      />

      <Text style={styles.section}>В продаже</Text>
      {current.length === 0 ? <Text style={[styles.muted, { marginBottom: space(4) }]}>Сейчас ничего не выставлено.</Text> : null}
      {current.map((l) => (
        <Card key={l.id}>
          <View style={styles.between}>
            <Text style={[styles.h2, { flex: 1 }]}>{l.title}</Text>
            <Text style={{ fontWeight: '800', color: colors.primary }}>{money(l.price)}</Text>
          </View>
          <Text style={[styles.muted, { marginTop: space(1) }]}>
            {l.venue?.name} · {pickupWindow(l.pickup_start, l.pickup_end)}
          </Text>
          <View style={[styles.between, { marginTop: space(3) }]}>
            <Text style={styles.body}>
              Забронировано {l.quantity_total - l.quantity_left} из {l.quantity_total}
            </Text>
            <Button title="Снять" variant="danger" small onPress={() => close(l)} />
          </View>
        </Card>
      ))}

      {past.length > 0 ? <Text style={[styles.section, { marginTop: space(4) }]}>Завершённые</Text> : null}
      {past.map((l) => (
        <Card key={l.id} style={{ opacity: 0.7 }}>
          <Text style={styles.h2}>{l.title}</Text>
          <Text style={[styles.muted, { marginTop: space(1) }]}>
            {pickupWindow(l.pickup_start, l.pickup_end)} · продано {l.quantity_total - l.quantity_left} из {l.quantity_total}
          </Text>
        </Card>
      ))}

      <Button title="Добавить ещё заведение" variant="secondary" onPress={() => navigation.navigate('VenueForm')} style={{ marginTop: space(4) }} />
    </ScrollView>
  );
}
