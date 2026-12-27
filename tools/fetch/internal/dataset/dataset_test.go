package dataset

import (
	"maps"
	"math"
	"strings"
	"testing"
)

func TestValidateWriterRecords(t *testing.T) {
	event := Record{"version": 1, "time": "2026-01-01T12:00:00Z", "title": "Note", "markdown": "Body"}
	price := Record{"version": 1, "time": "2026-01-01", "entity": "X", "open": 0., "high": 2., "low": 0., "close": 1.}
	if err := Validate(KindEvent, event); err != nil {
		t.Fatal(err)
	}
	if err := Validate(KindPrice, price); err != nil {
		t.Fatal(err)
	}
	for _, test := range []struct {
		kind   Kind
		record Record
		field  string
		value  any
	}{
		{KindEvent, event, "version", 2},
		{KindEvent, event, "time", "2026-01-01"},
		{KindEvent, event, "title", " "},
		{KindPrice, price, "time", "2026-02-30"},
		{KindPrice, price, "entity", nil},
		{KindPrice, price, "open", nil},
		{KindPrice, price, "high", math.NaN()},
		{KindPrice, price, "volume", math.Inf(1)},
	} {
		t.Run(string(test.kind)+"/"+test.field, func(t *testing.T) {
			bad := maps.Clone(test.record)
			bad[test.field] = test.value
			err := ValidateRecords(test.kind, []Record{test.record, bad})
			if err == nil || !strings.Contains(err.Error(), "record 2:") {
				t.Fatalf("want an error identifying the second record, got %v", err)
			}
		})
	}
}
