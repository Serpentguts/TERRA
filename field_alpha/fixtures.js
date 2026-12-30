"use strict";
const releases = [
  {
    "version": "R1",
    "namespace": "terra-fiction",
    "authorization": "TERRA authored synthetic fixtures only",
    "attribution": "TERRA · Fictional field guide",
    "rows": [
      {
        "id": "Fungi",
        "scientific": "Fungi"
      },
      {
        "id": "Plants",
        "scientific": "Plants"
      },
      {
        "id": "Insects",
        "scientific": "Insects"
      },
      {
        "id": "Birds",
        "scientific": "Birds"
      },
      {
        "id": "Reptiles",
        "scientific": "Reptiles"
      },
      {
        "id": "Amphibians",
        "scientific": "Amphibians"
      },
      {
        "id": "Mammals",
        "scientific": "Mammals"
      },
      {
        "id": "Other invertebrates",
        "scientific": "Other invertebrates"
      },
      {
        "id": "Microscopic life",
        "scientific": "Microscopic life"
      },
      {
        "id": "Drift forms",
        "scientific": "Drift forms"
      },
      {
        "id": "f",
        "parent": "Fungi",
        "scientific": "Lunavela",
        "common": "Mooncaps",
        "rank": "genus"
      },
      {
        "id": "cap",
        "parent": "f",
        "scientific": "Lunavela ficta",
        "common": "Moon cap",
        "rank": "species"
      },
      {
        "id": "gold",
        "parent": "f",
        "scientific": "Lunavela aurella",
        "common": "Golden ridgecap",
        "rank": "species"
      },
      {
        "id": "p",
        "parent": "Plants",
        "scientific": "Vesperifolia",
        "common": "Evening ferns",
        "rank": "genus"
      },
      {
        "id": "fern",
        "parent": "p",
        "scientific": "Vesperifolia spirula",
        "common": "Spiral fern",
        "rank": "species"
      },
      {
        "id": "m",
        "parent": "Plants",
        "scientific": "Muscella ficta",
        "common": "Moon cap",
        "rank": "species"
      },
      {
        "id": "i",
        "parent": "Insects",
        "scientific": "Rubripuncta",
        "common": "Ember beetles",
        "rank": "genus"
      },
      {
        "id": "bug",
        "parent": "i",
        "scientific": "Rubripuncta septella",
        "common": "Spotted ember beetle",
        "rank": "species"
      },
      {
        "id": "bird",
        "parent": "Birds",
        "scientific": "Cantillus fictus",
        "common": "Grove singer"
      },
      {
        "id": "rep",
        "parent": "Reptiles",
        "scientific": "Saxiluma",
        "common": "Stone runner",
        "rank": "genus"
      },
      {
        "id": "frog",
        "parent": "Amphibians",
        "scientific": "Rivuluma",
        "common": "Dew frog",
        "rank": "genus"
      },
      {
        "id": "mammal",
        "parent": "Mammals",
        "scientific": "Silvombra",
        "common": "Shade mouse",
        "rank": "genus"
      },
      {
        "id": "snail",
        "parent": "Other invertebrates",
        "scientific": "Helifolia",
        "common": "Leaf snail",
        "rank": "genus"
      },
      {
        "id": "cell",
        "parent": "Microscopic life",
        "scientific": "Vitrellum",
        "common": "Glass wheel",
        "rank": "unranked"
      },
      {
        "id": "other",
        "parent": "Drift forms",
        "scientific": "Nebulace",
        "common": "Mist coil"
      }
    ],
    "aliases": [
      {
        "id": "cap",
        "name": "Lunéa alba"
      },
      {
        "id": "fern",
        "name": "Fiddle fern"
      },
      {
        "id": "bug",
        "name": "Ruby ladybug"
      },
      {
        "id": "gold",
        "name": "Practice chanterelle"
      }
    ]
  },
  {
    "version": "R2",
    "namespace": "terra-fiction",
    "authorization": "TERRA authored synthetic fixtures only",
    "attribution": "TERRA · Fictional field guide",
    "rows": [
      {
        "id": "Fungi",
        "scientific": "Fungi"
      },
      {
        "id": "Plants",
        "scientific": "Plants"
      },
      {
        "id": "Insects",
        "scientific": "Insects"
      },
      {
        "id": "Birds",
        "scientific": "Birds"
      },
      {
        "id": "Reptiles",
        "scientific": "Reptiles"
      },
      {
        "id": "Amphibians",
        "scientific": "Amphibians"
      },
      {
        "id": "Mammals",
        "scientific": "Mammals"
      },
      {
        "id": "Other invertebrates",
        "scientific": "Other invertebrates"
      },
      {
        "id": "Microscopic life",
        "scientific": "Microscopic life"
      },
      {
        "id": "Drift forms",
        "scientific": "Drift forms"
      },
      {
        "id": "f",
        "parent": "Fungi",
        "scientific": "Lunavela",
        "common": "Mooncaps",
        "rank": "genus"
      },
      {
        "id": "cap",
        "parent": "f",
        "scientific": "Lunavela nova",
        "common": "Moon cap",
        "rank": "species"
      },
      {
        "id": "p",
        "parent": "Plants",
        "scientific": "Vesperifolia",
        "common": "Evening ferns",
        "rank": "genus"
      },
      {
        "id": "fern",
        "parent": "p",
        "scientific": "Vesperifolia spirula",
        "common": "Spiral fern",
        "rank": "species"
      },
      {
        "id": "m",
        "parent": "Plants",
        "scientific": "Muscella ficta",
        "common": "Moon cap",
        "rank": "species"
      },
      {
        "id": "i",
        "parent": "Insects",
        "scientific": "Rubripuncta",
        "common": "Ember beetles",
        "rank": "genus"
      },
      {
        "id": "bug",
        "parent": "i",
        "scientific": "Rubripuncta septella",
        "common": "Spotted ember beetle",
        "rank": "species"
      },
      {
        "id": "bird",
        "parent": "Birds",
        "scientific": "Cantillus fictus",
        "common": "Grove singer"
      },
      {
        "id": "rep",
        "parent": "Reptiles",
        "scientific": "Saxiluma",
        "common": "Stone runner",
        "rank": "genus"
      },
      {
        "id": "frog",
        "parent": "Amphibians",
        "scientific": "Rivuluma",
        "common": "Dew frog",
        "rank": "genus"
      },
      {
        "id": "mammal",
        "parent": "Mammals",
        "scientific": "Silvombra",
        "common": "Shade mouse",
        "rank": "genus"
      },
      {
        "id": "snail",
        "parent": "Other invertebrates",
        "scientific": "Helifolia",
        "common": "Leaf snail",
        "rank": "genus"
      },
      {
        "id": "cell",
        "parent": "Microscopic life",
        "scientific": "Vitrellum",
        "common": "Glass wheel",
        "rank": "unranked"
      },
      {
        "id": "other",
        "parent": "Drift forms",
        "scientific": "Nebulace",
        "common": "Mist coil"
      }
    ],
    "aliases": [
      {
        "id": "cap",
        "name": "Lunéa alba"
      },
      {
        "id": "fern",
        "name": "Fiddle fern"
      },
      {
        "id": "bug",
        "name": "Ruby ladybug"
      }
    ]
  }
];
const checksums = {"R1": "f87aaddfc5011ba8408751d2e9dd38f9292cf78affdc1492e48e78351c769efd", "R2": "8c60017028f5a3aa5cf1c29a239c4c5299cba4f1a24f65755fecec1e1d5397be"};
